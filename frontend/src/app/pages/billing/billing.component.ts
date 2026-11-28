import { CommonModule, DecimalPipe } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { UiService } from '../../core/ui.service';
import { MembershipPlan } from '../../models/models';
import { IconComponent } from '../../shared/icon.component';
import previewPlans from '../memberships/memberships.preview.json';

@Component({
  selector: 'app-billing',
  standalone: true,
  imports: [CommonModule, DecimalPipe, IconComponent],
  templateUrl: './billing.component.html',
  styleUrl: './billing.component.scss',
})
export class BillingComponent implements OnInit {
  isPaymentsPage = false;
  loading = false;
  plans: MembershipPlan[] = previewPlans as MembershipPlan[];
  paymentsApiPending = true;
  paymentSummary = { total: 0, monthly_revenue: 0 };

  constructor(
    public auth: AuthService,
    private ui: UiService,
    private route: ActivatedRoute,
  ) {}

  ngOnInit(): void {
    this.isPaymentsPage = this.route.snapshot.data['payments'] === true;
  }

  get monthRevenue(): number {
    return this.paymentSummary.monthly_revenue;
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
    this.ui.show('Payment recording form will be connected with the live API.', 'info');
  }
}
