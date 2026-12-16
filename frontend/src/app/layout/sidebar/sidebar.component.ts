import { TitleCasePipe, UpperCasePipe } from '@angular/common';
import { Component, computed, inject, input, output } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterLinkActive } from '@angular/router';
import {
  Activity01Icon,
  Analytics01Icon,
  Building03Icon,
  Calendar01Icon,
  CalendarCheck01Icon,
  CalendarClockIcon,
  ChartLineData01Icon,
  Copy01Icon,
  CreditCardIcon,
  DashboardSquare01Icon,
  Dumbbell01Icon,
  HelpCircleIcon,
  Notification01Icon,
  Settings02Icon,
  Shield01Icon,
  UserGroupIcon,
  UserStar01Icon,
  Wallet01Icon,
} from '@hugeicons/core-free-icons';
import { filter, map } from 'rxjs';
import { User } from '../../models/models';
import { AvatarComponent } from '../../shared/avatar.component';
import {
  BranchedMenuComponent,
  BranchedMenuItem,
  BranchedMenuLeaf,
} from '../../shared/branched-menu.component';
import { HugeiconComponent } from '../../shared/hugeicon.component';
import { IconComponent } from '../../shared/icon.component';

@Component({
  selector: 'app-sidebar',
  imports: [
    AvatarComponent,
    BranchedMenuComponent,
    HugeiconComponent,
    IconComponent,
    RouterLink,
    RouterLinkActive,
    TitleCasePipe,
    UpperCasePipe,
  ],
  templateUrl: './sidebar.component.html',
  styleUrl: './sidebar.component.scss',
})
export class SidebarComponent {
  private readonly router = inject(Router);

  readonly user = input.required<User | null | undefined>();
  readonly gymName = input.required<string>();
  readonly unread = input(0);
  readonly mobileOpen = input(false);
  readonly dismissed = output<void>();
  readonly signOut = output<void>();

  protected readonly helpIcon = HelpCircleIcon;
  protected readonly settingsIcon = Settings02Icon;

  protected readonly currentUrl = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      map(() => this.router.url),
    ),
    { initialValue: this.router.url },
  );

  protected readonly navigation = computed<BranchedMenuItem[]>(() => {
    const unreadCount = this.unread();

    switch (this.user()?.role) {
      case 'owner':
        return [
          {
            label: 'Overview & Gym',
            icon: DashboardSquare01Icon,
            children: [
              { value: '/dashboard', label: 'Overview', icon: DashboardSquare01Icon },
              { value: '/branches', label: 'Branches', icon: Building03Icon },
              { value: '/reports', label: 'Reports', icon: Analytics01Icon },
              {
                value: '/notifications',
                label: 'Notifications',
                icon: Notification01Icon,
                badge: unreadCount,
              },
            ],
          },
          {
            label: 'People & Schedule',
            icon: UserGroupIcon,
            children: [
              { value: '/members', label: 'Members', icon: UserGroupIcon },
              { value: '/coaches', label: 'Coaches', icon: UserStar01Icon },
              { value: '/attendance', label: 'Attendance', icon: CalendarCheck01Icon },
              { value: '/calendar', label: 'Calendar', icon: Calendar01Icon },
              { value: '/schedule-requests', label: 'Schedule Requests', icon: CalendarClockIcon },
            ],
          },
          {
            label: 'Training & Content',
            icon: Dumbbell01Icon,
            children: [
              { value: '/workouts', label: 'Workout Plans', icon: Dumbbell01Icon },
              { value: '/exercise-packs', label: 'Exercise Packs', icon: Copy01Icon },
              { value: '/exercises', label: 'Exercise Library', icon: Activity01Icon },
              { value: '/progress', label: 'Member Progress', icon: ChartLineData01Icon },
            ],
          },
          {
            label: 'Billing & Plans',
            icon: Wallet01Icon,
            children: [
              { value: '/memberships', label: 'Memberships', icon: CreditCardIcon },
              { value: '/payments', label: 'Payments', icon: Wallet01Icon },
              { value: '/subscription', label: 'Platform subscription', icon: Shield01Icon },
            ],
          },
        ];

      case 'coach':
        return [
          {
            label: 'Workspace',
            icon: DashboardSquare01Icon,
            children: [
              { value: '/dashboard', label: 'Overview', icon: DashboardSquare01Icon },
              { value: '/members', label: 'My Members', icon: UserGroupIcon },
              {
                value: '/notifications',
                label: 'Notifications',
                icon: Notification01Icon,
                badge: unreadCount,
              },
            ],
          },
          {
            label: 'Coaching & Training',
            icon: Dumbbell01Icon,
            children: [
              { value: '/workouts', label: 'Workout Plans', icon: Dumbbell01Icon },
              { value: '/exercise-packs', label: 'Exercise Packs', icon: Copy01Icon },
              { value: '/exercises', label: 'Exercise Library', icon: Activity01Icon },
              { value: '/progress', label: 'Member Progress', icon: ChartLineData01Icon },
            ],
          },
          {
            label: 'Schedule & Attendance',
            icon: Calendar01Icon,
            children: [
              { value: '/calendar', label: 'Calendar', icon: Calendar01Icon },
              { value: '/schedule-requests', label: 'Schedule Requests', icon: CalendarClockIcon },
              { value: '/attendance', label: 'Attendance', icon: CalendarCheck01Icon },
            ],
          },
        ];

      case 'member':
        return [
          {
            label: 'My Hub',
            icon: DashboardSquare01Icon,
            children: [
              { value: '/dashboard', label: 'My Overview', icon: DashboardSquare01Icon },
              {
                value: '/notifications',
                label: 'Notifications',
                icon: Notification01Icon,
                badge: unreadCount,
              },
            ],
          },
          {
            label: 'Training & Schedule',
            icon: Dumbbell01Icon,
            children: [
              { value: '/workouts', label: 'My Schedule', icon: Dumbbell01Icon },
              { value: '/calendar', label: 'Calendar', icon: Calendar01Icon },
              { value: '/schedule-requests', label: 'Schedule Requests', icon: CalendarClockIcon },
              { value: '/exercises', label: 'Exercise Library', icon: Activity01Icon },
            ],
          },
          {
            label: 'Progress & Account',
            icon: ChartLineData01Icon,
            children: [
              { value: '/progress', label: 'My Progress', icon: ChartLineData01Icon },
              { value: '/attendance', label: 'Attendance', icon: CalendarCheck01Icon },
              { value: '/memberships', label: 'Membership', icon: CreditCardIcon },
            ],
          },
        ];

      default:
        return [];
    }
  });

  protected onMenuSelect(event: { value: string; item: BranchedMenuLeaf }): void {
    void this.router.navigateByUrl(event.value);
    this.dismissed.emit();
  }
}
