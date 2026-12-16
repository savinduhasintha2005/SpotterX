import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, OnInit } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Subscription } from 'rxjs';
import { ApiService } from '@spotterx/core/api.service';
import { AuthService } from '@spotterx/core/auth.service';
import { UiService } from '@spotterx/core/ui.service';
import { AvatarComponent } from '@spotterx/shared/avatar.component';
import { IconComponent } from '@spotterx/shared/icon.component';

@Component({
  selector: 'app-admin-shell',
  standalone: true,
  imports: [
    CommonModule,
    RouterLink,
    RouterLinkActive,
    RouterOutlet,
    IconComponent,
    AvatarComponent,
  ],
  templateUrl: './admin-shell.component.html',
})
export class AdminShellComponent implements OnInit, OnDestroy {
  mobileOpen = false;
  unread = 0;
  private changes?: Subscription;
  private timer?: ReturnType<typeof setInterval>;
  links = [
    {
      name: 'Platform overview',
      path: '/admin',
      icon: 'dashboard',
      exact: true,
    },
    {
      name: 'Gyms & applications',
      path: '/admin/gyms',
      icon: 'building',
      exact: false,
    },
    {
      name: 'Payment reviews',
      path: '/admin/payments',
      icon: 'wallet',
      exact: false,
    },
    {
      name: 'Subscription plans',
      path: '/admin/plans',
      icon: 'star',
      exact: false,
    },
    {
      name: 'Audit history',
      path: '/admin/audit',
      icon: 'shield',
      exact: false,
    },
    {
      name: 'Support',
      path: '/admin/support',
      icon: 'help',
      exact: false,
    },
    {
      name: 'Notifications',
      path: '/admin/notifications',
      icon: 'bell',
      exact: false,
    },
  ];

  constructor(
    public auth: AuthService,
    private api: ApiService,
    private ui: UiService,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    this.refresh();
    this.changes = this.ui.changed.subscribe(() => this.refresh());
    this.timer = setInterval(() => {
      if (document.visibilityState === 'visible' && navigator.onLine) {
        this.refresh();
      }
    }, 60000);
  }

  refresh(): void {
    this.api.get<{ unread: number }>('/notifications/summary').subscribe({
      next: (result) => {
        this.unread = result.unread;
        this.cdr.markForCheck();
      },
      error: () => {
        this.unread = 0;
        this.cdr.markForCheck();
      },
    });
  }

  ngOnDestroy(): void {
    this.changes?.unsubscribe();
    clearInterval(this.timer);
  }
}
