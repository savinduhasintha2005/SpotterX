import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { firstValueFrom, forkJoin } from 'rxjs';
import { ApiService } from '@spotterx/core/api.service';
import { UiService } from '@spotterx/core/ui.service';
import { PageResult } from '@spotterx/models/models';
import {
  AuditEvent,
  GymDetail,
  PaymentProof,
  PlatformInvoice,
  PlatformPlan,
} from '@spotterx/models/platform.models';
import { AvatarComponent } from '@spotterx/shared/avatar.component';
import { FoldSendComponent } from '@spotterx/shared/fold-send.component';
import { IconComponent } from '@spotterx/shared/icon.component';
import { StatusBadgeComponent } from '@spotterx/shared/status-badge.component';

@Component({
  selector: 'app-admin-gym',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    RouterLink,
    IconComponent,
    AvatarComponent,
    FoldSendComponent,
    StatusBadgeComponent,
  ],
  templateUrl: './admin-gym.component.html',
})
export class AdminGymComponent implements OnInit {
  id = 0;
  data: GymDetail | null = null;
  plans: PlatformPlan[] = [];
  events: AuditEvent[] = [];
  loading = true;
  busy = '';
  showReceipt = '';
  receiptFailed = false;
  review = {
    decision: 'verify',
    fact_checked: false,
    public_note: '',
    internal_note: '',
    version: 1,
  };
  invoiceForm = {
    plan_id: 0,
    payment_url: '',
    instructions: '',
    due_at: '',
    reason: '',
  };
  subscriptionForm = {
    status: 'pending',
    plan_id: 0,
    period_end: '',
    version: 1,
    reason: '',
    public_note: '',
  };
  proofReasons: Record<number, string> = {};
  proofVerified: Record<number, boolean> = {};
  cancelReasons: Record<number, string> = {};

  constructor(
    private api: ApiService,
    private ui: UiService,
    private route: ActivatedRoute,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    this.id = Number(this.route.snapshot.paramMap.get('id'));
    this.load();
  }

  load(): void {
    this.loading = true;
    forkJoin({
      data: this.api.get<GymDetail>('/admin/gyms/' + this.id),
      plans: this.api.get<PlatformPlan[]>('/admin/plans'),
      audit: this.api.get<PageResult<AuditEvent>>(
        '/admin/audit?gym_id=' + this.id + '&limit=15',
      ),
    }).subscribe({
      next: (result) => {
        this.data = result.data;
        this.plans = result.plans;
        this.events = result.audit.items;
        this.loading = false;
        const a = this.data.application;
        const s = this.data.subscription;
        this.review = {
          decision: 'verify',
          fact_checked: false,
          public_note: '',
          internal_note: a.internal_note || '',
          version: a.version,
        };
        this.subscriptionForm = {
          status: s.effective_status,
          plan_id: s.plan_id,
          period_end: s.current_period_end
            ? this.localInput(new Date(s.current_period_end))
            : '',
          version: s.version,
          reason: '',
          public_note: s.public_note,
        };
        const requested = this.plans.find(
          (plan) =>
            plan.id === a.requested_plan_id &&
            Number(plan.price) > 0 &&
            plan.is_active,
        );
        const due = new Date();
        due.setDate(due.getDate() + 7);
        this.invoiceForm = {
          plan_id: requested?.id || this.paidPlans[0]?.id || 0,
          payment_url: '',
          instructions: '',
          due_at: this.localInput(due),
          reason: '',
        };
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.loading = false;
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }

  get paidPlans(): PlatformPlan[] {
    return this.plans.filter(
      (plan) => Number(plan.price) > 0 && plan.is_active,
    );
  }

  get selectedPlan(): PlatformPlan | undefined {
    return this.plans.find((plan) => plan.id === this.subscriptionForm.plan_id);
  }

  localInput(date: Date): string {
    return (
      date.getFullYear() +
      '-' +
      String(date.getMonth() + 1).padStart(2, '0') +
      '-' +
      String(date.getDate()).padStart(2, '0') +
      'T' +
      String(date.getHours()).padStart(2, '0') +
      ':' +
      String(date.getMinutes()).padStart(2, '0')
    );
  }

  reviewApplication(): void {
    if (this.busy) {
      return;
    }
    this.busy = 'application';
    this.api.post('/admin/gyms/' + this.id + '/review', this.review).subscribe({
      next: () => this.done('Registration decision saved.'),
      error: (error) => this.failed(error),
    });
  }

  sendPaymentLink = async (): Promise<void> => {
    if (this.busy) {
      return;
    }
    this.busy = 'invoice';
    try {
      await firstValueFrom(
        this.api.post('/admin/gyms/' + this.id + '/invoices', {
          ...this.invoiceForm,
          due_at: new Date(this.invoiceForm.due_at).toISOString(),
        }),
      );
      this.done('Payment link sent to the owner’s subscription profile.');
    } catch (error) {
      this.failed(error);
      throw error;
    }
  };

  changeSubscription(): void {
    if (this.busy) {
      return;
    }
    this.busy = 'subscription';
    const payload = {
      ...this.subscriptionForm,
      period_end: this.subscriptionForm.period_end
        ? new Date(this.subscriptionForm.period_end).toISOString()
        : null,
    };
    this.api
      .patch('/admin/gyms/' + this.id + '/subscription', payload)
      .subscribe({
        next: () =>
          this.done(
            'Subscription changed. The decision is recorded in audit history.',
          ),
        error: (error) => this.failed(error),
      });
  }

  reviewProof(
    proof: PaymentProof,
    invoice: PlatformInvoice,
    decision: string,
  ): void {
    const reason = this.proofReasons[proof.id];
    if (!reason || reason.trim().length < 5) {
      this.ui.show('Enter a clear reason for this payment decision.', 'error');
      return;
    }
    if (decision === 'approve' && !this.proofVerified[proof.id]) {
      this.ui.show(
        'Independently verify the payment with your provider before approving it.',
        'error',
      );
      return;
    }
    this.busy = 'proof-' + proof.id;
    this.api
      .post('/admin/proofs/' + proof.id + '/review', {
        decision: decision,
        reason: reason,
        payment_verified: !!this.proofVerified[proof.id],
        version: invoice.version,
      })
      .subscribe({
        next: () =>
          this.done(
            decision === 'approve'
              ? 'Payment approved and subscription activated.'
              : 'Receipt rejected; the owner has been notified.',
          ),
        error: (error) => this.failed(error),
      });
  }

  cancelInvoice(invoice: PlatformInvoice): void {
    const reason = this.cancelReasons[invoice.id];
    if (!reason || reason.trim().length < 5) {
      this.ui.show(
        'Enter a cancellation reason of at least 5 characters.',
        'error',
      );
      return;
    }
    this.busy = 'cancel-' + invoice.id;
    this.api
      .post('/admin/invoices/' + invoice.id + '/cancel', {
        reason: reason,
        version: invoice.version,
      })
      .subscribe({
        next: () =>
          this.done('Payment request cancelled; the owner has been notified.'),
        error: (error) => this.failed(error),
      });
  }

  openReceipt(proof: PaymentProof): void {
    this.showReceipt = proof.image_url;
    this.receiptFailed = false;
  }

  done(message: string): void {
    this.busy = '';
    this.ui.success(message);
    this.load();
    this.cdr.markForCheck();
  }

  failed(error: unknown): void {
    this.busy = '';
    this.ui.error(error);
    this.cdr.markForCheck();
  }

  actionLabel(value: string): string {
    return value.replace(/[._]/g, ' ');
  }
}
