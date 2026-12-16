import { Component, computed, input } from '@angular/core';
import { Dashboard } from '../../models/models';

@Component({
  selector: 'app-membership-donut',
  templateUrl: './membership-donut.component.html',
  styleUrl: './membership-donut.component.scss',
})
export class MembershipDonutComponent {
  readonly metrics = input.required<Dashboard['metrics']>();

  protected readonly totalMembersCount = computed(
    () => this.metrics()['total_members'] ?? this.metrics()['active_members'] ?? 0,
  );
  protected readonly unpaidMembersCount = computed(() => this.metrics()['unpaid_members'] ?? 0);
  protected readonly paidMembersCount = computed(
    () =>
      this.metrics()['paid_members'] ??
      Math.max(0, this.totalMembersCount() - this.unpaidMembersCount()),
  );
  protected readonly expiredMembersCount = computed(() => this.metrics()['expired_members'] ?? 0);
}
