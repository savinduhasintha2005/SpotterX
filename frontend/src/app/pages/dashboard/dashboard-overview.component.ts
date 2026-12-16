import { CommonModule } from '@angular/common';
import { Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Dashboard, UserRole } from '../../models/models';
import { IconComponent } from '../../shared/icon.component';

interface StatCard {
  label: string;
  value: number;
  icon: string;
  hint: string;
  money?: boolean;
}

@Component({
  selector: 'app-dashboard-overview',
  imports: [CommonModule, IconComponent, RouterLink],
  templateUrl: './dashboard-overview.component.html',
  styleUrl: './dashboard-overview.component.scss',
})
export class DashboardOverviewComponent {
  readonly role = input.required<UserRole | undefined>();
  readonly metrics = input.required<Dashboard['metrics']>();

  protected readonly stats = computed<StatCard[]>(() => {
    const m = this.metrics();
    if (this.role() === 'owner') {
      return [
        {
          label: 'Total members',
          value: m['total_members'] ?? 0,
          icon: 'users',
          hint: (m['active_members'] ?? 0) + ' active in your community',
        },
        {
          label: 'Monthly revenue',
          value: m['monthly_revenue'] ?? 0,
          icon: 'wallet',
          hint: 'Recorded payments this month',
          money: true,
        },
        {
          label: "Today's check-ins",
          value: m['today_visits'] ?? 0,
          icon: 'activity',
          hint: 'Showing up. Getting stronger.',
        },
        {
          label: 'Payments to review',
          value: m['unpaid_members'] ?? 0,
          icon: 'card',
          hint: (m['expired_members'] ?? 0) + ' memberships have expired',
        },
      ];
    }
    if (this.role() === 'coach') {
      return [
        {
          label: 'My members',
          value: m['active_members'] ?? 0,
          icon: 'users',
          hint: 'People on your coaching roster',
        },
        {
          label: 'Workouts completed',
          value: m['completed_workouts'] ?? 0,
          icon: 'dumbbell',
          hint: 'This month, across your members',
        },
        {
          label: 'Average consistency',
          value: m['consistency'] ?? 0,
          icon: 'chart',
          hint: 'Workout completion in the last 30 days',
        },
        {
          label: 'Schedule requests',
          value: m['pending_requests'] ?? 0,
          icon: 'calendar',
          hint: 'Ready for your attention',
        },
      ];
    }
    return [
      {
        label: 'Gym visits',
        value: m['monthly_visits'] ?? 0,
        icon: 'calendar',
        hint: 'Every visit counts · this month',
      },
      {
        label: 'Workouts completed',
        value: m['completed_workouts'] ?? 0,
        icon: 'dumbbell',
        hint: 'Getting closer to your goals',
      },
      {
        label: 'Workout streak',
        value: m['streak'] ?? 0,
        icon: 'flame',
        hint: 'Consecutive workout days',
      },
      {
        label: 'Consistency',
        value: m['consistency'] ?? 0,
        icon: 'chart',
        hint: 'Last 30 days · keep going',
      },
    ];
  });
}
