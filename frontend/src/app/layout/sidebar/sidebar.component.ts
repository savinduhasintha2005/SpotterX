import { TitleCasePipe, UpperCasePipe } from '@angular/common';
import { Component, computed, input, output } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { User } from '../../models/models';
import { AvatarComponent } from '../../shared/avatar.component';
import { IconComponent } from '../../shared/icon.component';

interface NavigationItem {
  label: string;
  icon: string;
  path?: string;
}

const overview = { label: 'Overview', icon: 'dashboard', path: '/dashboard' };
const notifications = { label: 'Notifications', icon: 'bell', path: '/notifications' };

@Component({
  selector: 'app-sidebar',
  imports: [
    AvatarComponent,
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
  readonly user = input.required<User | null | undefined>();
  readonly gymName = input.required<string>();
  readonly unread = input(0);
  readonly mobileOpen = input(false);
  readonly dismissed = output<void>();
  readonly signOut = output<void>();

  protected readonly navigation = computed<NavigationItem[]>(() => {
    switch (this.user()?.role) {
      case 'owner':
        return [
          overview,
          { label: 'Branches', icon: 'building', path: '/branches' },
          { label: 'Platform subscription', icon: 'shield', path: '/subscription' },
          { label: 'Members', icon: 'users', path: '/members' },
          { label: 'Coaches', icon: 'dumbbell', path: '/coaches' },
          { label: 'Exercise Packs', icon: 'copy', path: '/exercise-packs' },
          { label: 'Exercise Library', icon: 'activity', path: '/exercises' },
          { label: 'Memberships', icon: 'card', path: '/memberships' },
          { label: 'Payments', icon: 'wallet', path: '/payments' },
          { label: 'Attendance', icon: 'calendar', path: '/attendance' },
          { label: 'Reports', icon: 'chart', path: '/reports' },
          { label: 'Member Progress', icon: 'chart', path: '/progress' },
          { label: 'Reports', icon: 'chart' },
          notifications,
        ];
      case 'coach':
        return [
          overview,
          { label: 'My Members', icon: 'users', path: '/members' },
          { label: 'Workout Plans', icon: 'dumbbell' },
          { label: 'Exercise Packs', icon: 'copy', path: '/exercise-packs' },
          { label: 'Exercise Library', icon: 'activity', path: '/exercises' },
          { label: 'Workout Plans', icon: 'dumbbell', path: '/workouts' },
          { label: 'Exercise Packs', icon: 'copy' },
          { label: 'Exercise Library', icon: 'activity' },
          { label: 'Member Progress', icon: 'chart', path: '/progress' },
          { label: 'Attendance', icon: 'calendar', path: '/attendance' },
          notifications,
        ];
      case 'member':
        return [
          { ...overview, label: 'My Overview' },
          { label: 'Calendar', icon: 'calendar' },
          { label: 'Calendar', icon: 'calendar', path: '/calendar' },
          { label: 'My Schedule', icon: 'dumbbell' },
          { label: 'Exercise Library', icon: 'activity', path: '/exercises' },
          { label: 'My Schedule', icon: 'dumbbell', path: '/workouts' },
          { label: 'Exercise Library', icon: 'activity' },
          { label: 'My Progress', icon: 'chart', path: '/progress' },
          { label: 'Membership', icon: 'card', path: '/memberships' },
          { label: 'Attendance', icon: 'activity', path: '/attendance' },
          notifications,
        ];
      default:
        return [];
    }
  });
}
