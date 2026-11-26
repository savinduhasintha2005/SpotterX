import { Component, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AvatarComponent } from '../../shared/avatar.component';
import { IconComponent } from '../../shared/icon.component';

@Component({
  selector: 'app-sidebar',
  imports: [AvatarComponent, IconComponent, RouterLink],
  templateUrl: './sidebar.component.html',
  styleUrl: './sidebar.component.scss',
})
export class SidebarComponent {
  readonly ownerName = input.required<string>();
  readonly gymName = input.required<string>();
  readonly mobileOpen = input(false);
  readonly dismissed = output<void>();

  protected readonly navigation: { label: string; icon: string; path?: string }[] = [
    { label: 'Overview', icon: 'dashboard' },
    { label: 'Branches', icon: 'building' },
    { label: 'Platform subscription', icon: 'shield' },
    { label: 'Members', icon: 'users' },
    { label: 'Coaches', icon: 'dumbbell', path: '/coaches' },
    { label: 'Exercise Packs', icon: 'copy' },
    { label: 'Exercise Library', icon: 'activity' },
    { label: 'Memberships', icon: 'card' },
    { label: 'Payments', icon: 'wallet' },
    { label: 'Attendance', icon: 'calendar' },
    { label: 'Reports', icon: 'chart' },
    { label: 'Notifications', icon: 'bell' },
  ];
}
