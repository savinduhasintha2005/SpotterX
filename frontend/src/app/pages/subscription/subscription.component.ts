import { CurrencyPipe, DatePipe, TitleCasePipe } from '@angular/common';
import { Component, DestroyRef, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Observable, firstValueFrom, forkJoin } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { UiService, errorMessage } from '../../core/ui.service';
import { Gym } from '../../models/models';
import { GymDetail, PlatformInvoice, PlatformPlan } from '../../models/platform.models';
import { FoldSendComponent } from '../../shared/fold-send.component';

@Component({
  imports: [CurrencyPipe, DatePipe, FoldSendComponent, FormsModule, RouterLink, TitleCasePipe],
  selector: 'app-subscription',
  templateUrl: './subscription.component.html',
  styleUrl: './subscription.component.scss',
})
export class SubscriptionComponent implements OnInit {
  private readonly auth = inject(AuthService);
  private readonly api = inject(ApiService);
  private readonly ui = inject(UiService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly detail = signal<GymDetail | null>(null);
  protected readonly plans = signal<PlatformPlan[]>([]);
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly busy = signal(false);
  protected readonly actionError = signal('');
  protected planId = 0;
  protected planNote = '';
  protected reference: Record<number, string> = {};
  protected files: Record<number, File> = {};
  protected gymForm: Pick<Gym, 'name' | 'address' | 'contact_phone' | 'description'> | null = null;

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.error.set('');
    forkJoin({
      detail: this.api.get<GymDetail>('/platform/me'),
      plans: this.api.get<PlatformPlan[]>('/platform/plans'),
      user: this.auth.loadUser(),
    })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: ({ detail, plans }) => {
          this.detail.set(detail);
          this.plans.set(plans);
          this.planId = plans.some((plan) => plan.id === this.planId)
            ? this.planId
            : (detail.application?.requested_plan_id ??
              detail.subscription?.plan_id ??
              plans[0]?.id ??
              0);
          if (!plans.some((plan) => plan.id === this.planId)) this.planId = plans[0]?.id ?? 0;
          this.loading.set(false);
        },
        error: (err: unknown) => {
          this.error.set(errorMessage(err));
          this.loading.set(false);
        },
      });
  }

  protected readonly requestPlan = async (): Promise<void> => {
    if (!this.planId || this.busy() || this.loading()) return;
    this.busy.set(true);
    this.actionError.set('');
    try {
      await firstValueFrom(
        this.api
          .post('/platform/plan-request', { plan_id: this.planId, note: this.planNote })
          .pipe(takeUntilDestroyed(this.destroyRef)),
      );
      this.busy.set(false);
      this.planNote = '';
      this.ui.success('Plan request sent.');
      this.load();
    } catch (err: unknown) {
      this.actionError.set(errorMessage(err));
      this.busy.set(false);
      throw err;
    }
  };

  protected acceptingReceipt(invoice: PlatformInvoice): boolean {
    return !invoice.is_overdue && ['awaiting_payment', 'rejected'].includes(invoice.status);
  }

  protected pickFile(invoiceId: number, event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (file) this.files[invoiceId] = file;
    else delete this.files[invoiceId];
  }

  protected submitReceipt(invoice: PlatformInvoice): void {
    const file = this.files[invoice.id];
    if (!file || !this.acceptingReceipt(invoice)) return;
    const form = new FormData();
    form.set('image', file);
    form.set('reference', this.reference[invoice.id] ?? '');
    this.save(
      this.api.post(`/platform/invoices/${invoice.id}/proof`, form),
      'Receipt submitted for review.',
      () => {
        delete this.files[invoice.id];
        delete this.reference[invoice.id];
      },
    );
  }

  protected editGym(gym: Gym): void {
    const { name, address, contact_phone, description } = gym;
    this.actionError.set('');
    this.gymForm = { name, address, contact_phone, description };
  }

  protected saveGym(): void {
    if (!this.gymForm) return;
    this.save(this.api.patch('/gyms/me', this.gymForm), 'Gym details updated.', () => {
      this.gymForm = null;
    });
  }

  private save(request: Observable<unknown>, message: string, afterSave: () => void): void {
    if (this.busy() || this.loading()) return;
    this.busy.set(true);
    this.actionError.set('');
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: () => {
        this.busy.set(false);
        afterSave();
        this.ui.success(message);
        this.load();
      },
      error: (err: unknown) => {
        this.actionError.set(errorMessage(err));
        this.busy.set(false);
      },
    });
  }
}
