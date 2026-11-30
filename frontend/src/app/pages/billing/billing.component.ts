import { CommonModule, DecimalPipe } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { UiService, localDate } from '../../core/ui.service';
import { Member, MemberOption, MembershipPlan, Payment } from '../../models/models';
import { AvatarComponent } from '../../shared/avatar.component';
import { IconComponent } from '../../shared/icon.component';
import previewPlans from '../memberships/memberships.preview.json';

const SAMPLE_MEMBERS: MemberOption[] = [
  {
    id: 1,
    name: 'Sample Member (Preview)',
    fitness_goal: 'Strength',
    membership_plan_id: 1,
    renewal_date: localDate(),
    plan_price: 4900,
    plan_name: 'Monthly',
    duration_days: 30,
    last_period_end: null,
  },
  {
    id: 2,
    name: 'Sample Lifter (Preview)',
    fitness_goal: 'Hypertrophy',
    membership_plan_id: 2,
    renewal_date: localDate(),
    plan_price: 12500,
    plan_name: 'Quarterly',
    duration_days: 90,
    last_period_end: null,
  },
];

const SAMPLE_PAYMENTS: Payment[] = [
  {
    id: 1,
    member_id: 1,
    member_name: 'Sample Member (Preview)',
    member_avatar_seed: 'sample-member-1',
    amount: 4900,
    paid_on: '2026-11-01',
    period_start: '2026-11-01',
    period_end: '2026-11-30',
    method: 'Cash',
    reference: 'SAMPLE-001',
    receipt_number: 'RCP-SAMPLE-001',
  },
  {
    id: 2,
    member_id: 2,
    member_name: 'Sample Lifter (Preview)',
    member_avatar_seed: 'sample-member-2',
    amount: 12500,
    paid_on: '2026-10-15',
    period_start: '2026-10-15',
    period_end: '2027-01-12',
    method: 'Bank transfer',
    reference: 'SAMPLE-002',
    receipt_number: 'RCP-SAMPLE-002',
  },
];

const SAMPLE_MEMBER_PROFILE: Member = {
  id: 1,
  gym_id: 1,
  user_id: 1,
  avatar_seed: 'sample-member-1',
  avatar_style: 'notionists',
  can_access_gym: true,
  subscription_status: 'active',
  name: 'Sample Member (Preview)',
  email: 'sample.member@example.com',
  role: 'member',
  phone: '',
  is_active: true,
  joined_on: '2026-11-01',
  coach_id: 1,
  coach_name: 'Sample Coach (Preview)',
  membership_plan_id: 1,
  plan_name: 'Monthly (Sample)',
  plan_price: 4900,
  age: 28,
  height_cm: 175,
  weight_kg: 74,
  target_weight_kg: 72,
  fitness_goal: 'Strength',
  start_date: '2026-11-01',
  renewal_date: '2026-12-01',
  bmi: 24.2,
  membership_status: 'active',
  payment_status: 'paid',
  monthly_visits: 12,
  consistency: 85,
  completed_workouts: 10,
  scheduled_workouts: 12,
  weight_change: -0.5,
};

@Component({
  selector: 'app-billing',
  standalone: true,
  imports: [AvatarComponent, CommonModule, DecimalPipe, FormsModule, IconComponent],
  templateUrl: './billing.component.html',
  styleUrl: './billing.component.scss',
})
export class BillingComponent implements OnInit {
  isPaymentsPage = false;
  loading = false;
  saving = false;
  showPayment = false;
  plans: MembershipPlan[] = previewPlans as MembershipPlan[];
  payments: Payment[] = [];
  members: MemberOption[] = [];
  profile: Member | null = null;
  search = '';
  today = localDate();
  offset = 0;
  readonly pageSize = 50;
  paymentsApiPending = true;
  paymentSummary = { total: 0, monthly_revenue: 0 };
  paymentForm = {
    member_id: 0,
    amount: 4990,
    paid_on: localDate(),
    period_start: localDate(),
    period_end: localDate(),
    method: 'Cash',
    reference: '',
  };

  constructor(
    public auth: AuthService,
    private ui: UiService,
    private route: ActivatedRoute,
  ) {}

  ngOnInit(): void {
    this.isPaymentsPage = this.route.snapshot.data['payments'] === true;
    this.loadPreview();
  }

  private loadPreview(): void {
    if (this.auth.user?.role === 'owner' && this.isPaymentsPage) {
      this.members = SAMPLE_MEMBERS;
      this.payments = SAMPLE_PAYMENTS;
    } else if (this.auth.user?.role === 'member') {
      this.profile = SAMPLE_MEMBER_PROFILE;
      this.payments = [SAMPLE_PAYMENTS[0]];
    }
  }

  get filteredPayments(): Payment[] {
    const query = this.search.trim().toLowerCase();
    const list = query
      ? this.payments.filter(
          (payment) =>
            payment.member_name.toLowerCase().includes(query) ||
            payment.receipt_number.toLowerCase().includes(query) ||
            payment.method.toLowerCase().includes(query),
        )
      : this.payments;
    return list.slice(this.offset, this.offset + this.pageSize);
  }

  get total(): number {
    const query = this.search.trim().toLowerCase();
    if (!query) {
      return this.payments.length;
    }
    return this.payments.filter(
      (payment) =>
        payment.member_name.toLowerCase().includes(query) ||
        payment.receipt_number.toLowerCase().includes(query) ||
        payment.method.toLowerCase().includes(query),
    ).length;
  }

  get monthRevenue(): number {
    return this.paymentSummary.monthly_revenue;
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

  searchChanged(): void {
    this.offset = 0;
  }

  changePage(direction: number): void {
    this.offset = Math.max(0, this.offset + direction * this.pageSize);
  }

  openPlan(plan?: MembershipPlan): void {
    this.ui.show(
      plan
        ? `Edit form for '${plan.name}' will be connected with the live API.`
        : 'Add plan form will be connected with the live API.',
      'info',
    );
  }

  openPayment(): void {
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
}
