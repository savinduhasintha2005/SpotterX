import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, OnInit, computed, signal } from '@angular/core';
import {
  NavigationEnd,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import {
  Audit01Icon,
  Building03Icon,
  DashboardSquare01Icon,
  HelpCircleIcon,
  Notification01Icon,
  Settings02Icon,
  Shield01Icon,
  StarAward01Icon,
  Wallet01Icon,
} from '@hugeicons/core-free-icons';
import { Subscription, filter } from 'rxjs';
import { ApiService } from '@spotterx/core/api.service';
import { AuthService } from '@spotterx/core/auth.service';
import { UiService } from '@spotterx/core/ui.service';
import { AvatarComponent } from '@spotterx/shared/avatar.component';
import {
  BranchedMenuComponent,
  BranchedMenuItem,
  BranchedMenuLeaf,
} from '@spotterx/shared/branched-menu.component';
import { HugeiconComponent } from '@spotterx/shared/hugeicon.component';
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
    HugeiconComponent,
    BranchedMenuComponent,
    AvatarComponent,
  ],
  templateUrl: './admin-shell.component.html',
})
export class AdminShellComponent implements OnInit, OnDestroy {
  mobileOpen = false;
  readonly unreadCount = signal(0);
  readonly currentUrl = signal('/admin');
  readonly settingsIcon = Settings02Icon;

  private changes?: Subscription;
  private navSub?: Subscription;
  private timer?: ReturnType<typeof setInterval>;

  readonly menuItems = computed<BranchedMenuItem[]>(() => [
    {
      label: 'Platform',
      icon: DashboardSquare01Icon,
      children: [
        {
          value: '/admin',
          label: 'Platform overview',
          icon: DashboardSquare01Icon,
          exact: true,
        },
        {
          value: '/admin/gyms',
          label: 'Gyms & applications',
          icon: Building03Icon,
        },
      ],
    },
    {
      label: 'Billing & Plans',
      icon: Wallet01Icon,
      children: [
        {
          value: '/admin/payments',
          label: 'Payment reviews',
          icon: Wallet01Icon,
        },
        {
          value: '/admin/plans',
          label: 'Subscription plans',
          icon: StarAward01Icon,
        },
      ],
    },
    {
      label: 'Governance & Alerts',
      icon: Shield01Icon,
      children: [
        {
          value: '/admin/audit',
          label: 'Audit history',
          icon: Audit01Icon,
        },
        {
          value: '/admin/support',
          label: 'Support',
          icon: HelpCircleIcon,
        },
        {
          value: '/admin/notifications',
          label: 'Notifications',
          icon: Notification01Icon,
          badge: this.unreadCount(),
        },
      ],
    },
  ]);

  get unread(): number {
    return this.unreadCount();
  }

  constructor(
    public auth: AuthService,
    private api: ApiService,
    private ui: UiService,
    private router: Router,
    private cdr: ChangeDetectorRef,
  ) {
    this.currentUrl.set(this.router.url);
  }

  ngOnInit(): void {
    this.navSub = this.router.events
      .pipe(filter((event): event is NavigationEnd => event instanceof NavigationEnd))
      .subscribe(() => {
        this.currentUrl.set(this.router.url);
        this.cdr.markForCheck();
      });

    this.refresh();
    this.changes = this.ui.changed.subscribe(() => this.refresh());
    this.timer = setInterval(() => {
      if (document.visibilityState === 'visible' && navigator.onLine) {
        this.refresh();
      }
    }, 60000);
  }

  onMenuSelect(event: { value: string; item: BranchedMenuLeaf }): void {
    void this.router.navigateByUrl(event.value);
    this.mobileOpen = false;
  }

  refresh(): void {
    this.api.get<{ unread: number }>('/notifications/summary').subscribe({
      next: (result) => {
        this.unreadCount.set(result.unread);
        this.cdr.markForCheck();
      },
      error: () => {
        this.unreadCount.set(0);
        this.cdr.markForCheck();
      },
    });
  }

  ngOnDestroy(): void {
    this.changes?.unsubscribe();
    this.navSub?.unsubscribe();
    clearInterval(this.timer);
  }
}
