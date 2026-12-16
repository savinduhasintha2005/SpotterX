import { CommonModule, DecimalPipe } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { Subject, Subscription, debounceTime, forkJoin, of } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { UiService, localDate } from '../../core/ui.service';
import {
  Member,
  MemberOption,
  MembershipPlan,
  PageResult,
  Payment,
} from '../../models/models';
import { AvatarComponent } from '../../shared/avatar.component';
import { IconComponent } from '../../shared/icon.component';

@Component({
  selector: 'app-billing',
  standalone: true,
  imports: [AvatarComponent, CommonModule, DecimalPipe, FormsModule, IconComponent],
  templateUrl: './billing.component.html',
  styleUrl: './billing.component.scss',
})
export class BillingComponent implements OnInit, OnDestroy {
  isPaymentsPage = false;
  plans: MembershipPlan[] = [];
  payments: Payment[] = [];
  members: MemberOption[] = [];
  optionsLoading = false;
  profile: Member | null = null;
  loading = true;
  saving = false;
  showPayment = false;
  showPlan = false;
  editingPlanId: number | null = null;
  search = '';
  today = localDate();
  total = 0;
  offset = 0;
  readonly pageSize = 50;
  paymentSummary = { total_count: 0, current_month_amount: 0 as number | string };
  private request?: Subscription;
  private searchChanges = new Subject<void>();
  private searchSubscription?: Subscription;
  paymentForm = {
    member_id: 0,
    amount: 4990,
    paid_on: localDate(),
    period_start: localDate(),
    period_end: localDate(),
    method: 'Cash',
    reference: '',
  };
  planForm = {
    name: '',
    price: 4990,
    duration_days: 30,
    description: '',
    is_active: true,
  };

  constructor(
    private api: ApiService,
    public auth: AuthService,
    private ui: UiService,
    private route: ActivatedRoute,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    this.searchSubscription = this.searchChanges
      .pipe(debounceTime(250))
      .subscribe(() => {
        this.offset = 0;
        this.loadPayments();
      });
    this.isPaymentsPage = this.route.snapshot.data['payments'] === true;
    this.load();
  }

  load(): void {
    this.loadPayments();
    this.api.get<MembershipPlan[]>('/memberships').subscribe({
      next: (plans) => {
        this.plans = plans;
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
    if (this.auth.user?.role === 'owner' && this.isPaymentsPage) {
      this.optionsLoading = true;
      this.api.all<MemberOption>('/members/options', 500).subscribe({
        next: (items) => {
          this.members = items;
          this.optionsLoading = false;
          this.cdr.markForCheck();
        },
        error: (error) => {
          this.optionsLoading = false;
          this.ui.error(error);
          this.cdr.markForCheck();
        },
      });
    } else if (this.auth.user?.role === 'member') {
      this.api.get<Member>('/members/me').subscribe({
        next: (profile) => {
          this.profile = profile;
          this.cdr.markForCheck();
        },
        error: (error) => {
          this.ui.error(error);
          this.cdr.markForCheck();
        },
      });
    }
  }

  private get paymentQuery(): string {
    return '/payments?search=' + encodeURIComponent(this.search);
  }

  loadPayments(): void {
    this.request?.unsubscribe();
    this.loading = true;
    const history = this.isPaymentsPage || this.auth.user?.role === 'member';
    this.request = forkJoin({
      summary: history
        ? this.api.get<{ total_count: number; current_month_amount: number | string }>('/payments/summary')
        : of({ total_count: 0, current_month_amount: 0 }),
      payments: history
        ? this.api.get<PageResult<Payment>>(
            `${this.paymentQuery}&limit=${this.pageSize}&offset=${this.offset}`,
          )
        : of({ items: [], total: 0 }),
    }).subscribe({
      next: (result) => {
        this.paymentSummary = result.summary;
        this.payments = result.payments.items;
        this.total = result.payments.total;
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.loading = false;
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }

  get filteredPayments(): Payment[] {
    return this.payments;
  }

  get monthRevenue(): number {
    return Number(this.paymentSummary.current_month_amount);
  }

  searchChanged(): void {
    this.searchChanges.next();
  }

  changePage(direction: number): void {
    this.offset = Math.max(0, this.offset + direction * this.pageSize);
    this.loadPayments();
  }

  get remainingDays(): number {
    return this.profile
      ? Math.max(
          0,
          Math.ceil(
            (new Date(this.profile.renewal_date + 'T00:00:00').getTime() -
              new Date(this.today + 'T00:00:00').getTime()) /
              86400000,
          ),
        )
      : 0;
  }

  openPayment(): void {
    if (this.optionsLoading) return;
    if (!this.members.length) {
      this.ui.show('Add a member before recording a payment.', 'error');
      return;
    }
    this.paymentForm = {
      member_id: this.members[0].id,
      amount: 4990,
      paid_on: localDate(),
      period_start: localDate(),
      period_end: localDate(),
      method: 'Cash',
      reference: '',
    };
    this.paymentMemberChanged();
    this.showPayment = true;
  }

  paymentMemberChanged(): void {
    const member = this.members.find(
      (item) => item.id === this.paymentForm.member_id,
    );
    if (!member) {
      return;
    }
    const plan = this.plans.find(
      (item) => item.id === member.membership_plan_id,
    );
    this.paymentForm.amount = Number(plan?.price ?? member.plan_price);
    const lastEnd = member.last_period_end;
    let start = new Date(this.today + 'T12:00:00');
    if (lastEnd && lastEnd >= this.today) {
      start = new Date(lastEnd + 'T12:00:00');
      start.setDate(start.getDate() + 1);
    }
    this.paymentForm.period_start = this.dateString(start);
    this.updatePeriodEnd();
  }

  dateString(date: Date): string {
    return (
      date.getFullYear() +
      '-' +
      String(date.getMonth() + 1).padStart(2, '0') +
      '-' +
      String(date.getDate()).padStart(2, '0')
    );
  }

  updatePeriodEnd(): void {
    const member = this.members.find(
      (item) => item.id === this.paymentForm.member_id,
    );
    const plan = this.plans.find(
      (item) => item.id === member?.membership_plan_id,
    );
    const end = new Date(this.paymentForm.period_start + 'T12:00:00');
    end.setDate(
      end.getDate() + (plan?.duration_days || member?.duration_days || 30) - 1,
    );
    this.paymentForm.period_end = this.dateString(end);
  }

  savePayment(): void {
    if (this.saving) {
      return;
    }
    this.saving = true;
    this.api.post('/payments', this.paymentForm).subscribe({
      next: () => {
        this.saving = false;
        this.showPayment = false;
        this.ui.success('Payment recorded and membership dates updated.');
        this.load();
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.saving = false;
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }

  openPlan(plan?: MembershipPlan): void {
    this.editingPlanId = plan?.id || null;
    this.planForm = plan
      ? {
          name: plan.name,
          price: Number(plan.price),
          duration_days: plan.duration_days,
          description: plan.description,
          is_active: plan.is_active,
        }
      : {
          name: '',
          price: 4990,
          duration_days: 30,
          description: '',
          is_active: true,
        };
    this.showPlan = true;
  }

  savePlan(): void {
    if (this.saving) {
      return;
    }
    this.saving = true;
    const request = this.editingPlanId
      ? this.api.patch('/memberships/' + this.editingPlanId, this.planForm)
      : this.api.post('/memberships', this.planForm);
    request.subscribe({
      next: () => {
        this.saving = false;
        this.showPlan = false;
        this.ui.success('Membership plan saved.');
        this.load();
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.saving = false;
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }

  ngOnDestroy(): void {
    this.request?.unsubscribe();
    this.searchSubscription?.unsubscribe();
  }
}
