import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, HostListener, OnDestroy, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Subscription, forkJoin } from 'rxjs';
import { ApiService } from '@spotterx/core/api.service';
import { UiService } from '@spotterx/core/ui.service';
import { environment } from '../../environment';
import { AppNotification, PageResult } from '@spotterx/models/models';
import {
  AuditEvent,
  PlatformGym,
  PlatformInvoice,
  PlatformOverview,
  PlatformPlan,
} from '@spotterx/models/platform.models';
import { AvatarComponent } from '@spotterx/shared/avatar.component';
import { IconComponent } from '@spotterx/shared/icon.component';
import { StatusBadgeComponent } from '@spotterx/shared/status-badge.component';

@Component({
  selector: 'app-admin',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    RouterLink,
    IconComponent,
    AvatarComponent,
    StatusBadgeComponent,
  ],
  templateUrl: './admin.component.html',
})
export class AdminComponent implements OnInit, OnDestroy {
  page = 'overview';
  loading = true;
  refreshing = false;
  updateFailed = false;
  lastUpdated: Date | null = null;
  readonly registrationUrl = new URL('/login?mode=register', environment.userPortalUrl).href;
  private timer?: ReturnType<typeof setInterval>;
  private currentRequest?: Subscription;
  private appliedSearch = '';
  private appliedStatus = 'all';
  overview: PlatformOverview | null = null;
  storage: { driver: string; configured: boolean; max_upload_bytes: number } | null = null;
  gyms: PlatformGym[] = [];
  plans: PlatformPlan[] = [];
  invoices: PlatformInvoice[] = [];
  events: AuditEvent[] = [];
  notifications: AppNotification[] = [];
  total = 0;
  offset = 0;
  search = '';
  status = 'all';
  showPlan = false;
  saving = false;
  editingPlanId: number | null = null;
  featuresText = '';
  planForm = this.emptyPlan();
  titles: Record<string, string> = {
    overview: 'Platform overview',
    gyms: 'Gyms & applications',
    payments: 'Payment reviews',
    plans: 'Subscription plans',
    audit: 'Audit history',
    notifications: 'Platform notifications',
  };
  descriptions: Record<string, string> = {
    overview:
      'A clear view of your platform, the gyms it supports and what needs your attention.',
    gyms: 'Review the people, businesses and communities joining SpotterX.',
    payments: 'Independently verify payments before granting subscription access.',
    plans:
      'Configure your pricing, limits and availability without changing existing receipts.',
    audit: 'A permanent record of who changed what, when and why.',
    notifications: 'Registration, payment and subscription updates in one place.',
  };

  constructor(
    private api: ApiService,
    private ui: UiService,
    private route: ActivatedRoute,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    this.page = this.route.snapshot.data['page'] || 'overview';
    this.status =
      this.route.snapshot.queryParamMap.get('status') ||
      (this.page === 'payments' ? 'proof_submitted' : 'all');
    this.appliedStatus = this.status;
    this.load();
    this.timer = setInterval(() => this.refreshInBackground(), 5000);
  }

  @HostListener('window:focus')
  @HostListener('window:online')
  @HostListener('document:visibilitychange')
  refreshInBackground(): void {
    if (
      document.visibilityState !== 'visible' ||
      !navigator.onLine ||
      this.page === 'plans' ||
      this.loading ||
      this.refreshing ||
      this.showPlan ||
      this.saving
    ) {
      return;
    }
    this.load(true);
  }

  ngOnDestroy(): void {
    clearInterval(this.timer);
    this.currentRequest?.unsubscribe();
  }

  emptyPlan() {
    return {
      slug: '',
      name: '',
      description: '',
      price: 0,
      currency: 'LKR',
      duration_days: 30,
      member_limit: 100,
      coach_limit: 2,
      features: [] as string[],
      is_active: true,
      sort_order: 0,
      version: 1,
      reason: '',
    };
  }

  load(background = false): void {
    this.currentRequest?.unsubscribe();
    this.refreshing = true;
    if (!background) {
      this.loading = true;
      this.appliedSearch = this.search;
      this.appliedStatus = this.status;
    }
    if (this.page === 'overview') {
      this.currentRequest = forkJoin({
        overview: this.api.get<PlatformOverview>('/admin/overview'),
        storage: this.api.get<NonNullable<AdminComponent['storage']>>('/admin/storage'),
        queue: this.api.get<PageResult<PlatformGym>>(
          '/admin/gyms?limit=5&status=pending_review',
        ),
      }).subscribe({
        next: (data) => {
          this.overview = data.overview;
          this.storage = data.storage;
          this.gyms = data.queue.items;
          this.finishedRefresh();
        },
        error: (error) => this.failed(error, background),
      });
    }
    if (this.page === 'gyms') {
      this.currentRequest = this.api
        .get<PageResult<PlatformGym>>(
          '/admin/gyms?limit=20&offset=' +
            this.offset +
            '&search=' +
            encodeURIComponent(this.appliedSearch) +
            '&status=' +
            this.appliedStatus,
        )
        .subscribe({
          next: (data) => {
            this.gyms = data.items;
            this.total = data.total;
            this.finishedRefresh();
          },
          error: (error) => this.failed(error, background),
        });
    }
    if (this.page === 'payments') {
      this.currentRequest = this.api
        .get<PageResult<PlatformInvoice>>(
          '/admin/invoices?limit=20&offset=' +
            this.offset +
            '&status=' +
            this.appliedStatus,
        )
        .subscribe({
          next: (data) => {
            this.invoices = data.items;
            this.total = data.total;
            this.finishedRefresh();
          },
          error: (error) => this.failed(error, background),
        });
    }
    if (this.page === 'plans') {
      this.currentRequest = this.api
        .get<PlatformPlan[]>('/admin/plans')
        .subscribe({
          next: (data) => {
            this.plans = data;
            this.finishedRefresh();
          },
          error: (error) => this.failed(error, background),
        });
    }
    if (this.page === 'audit') {
      this.currentRequest = this.api
        .get<PageResult<AuditEvent>>(
          '/admin/audit?limit=30&offset=' + this.offset,
        )
        .subscribe({
          next: (data) => {
            this.events = data.items;
            this.total = data.total;
            this.finishedRefresh();
          },
          error: (error) => this.failed(error, background),
        });
    }
    if (this.page === 'notifications') {
      this.currentRequest = this.api
        .get<AppNotification[]>('/notifications')
        .subscribe({
          next: (data) => {
            this.notifications = data;
            this.finishedRefresh();
          },
          error: (error) => this.failed(error, background),
        });
    }
  }

  finishedRefresh(): void {
    this.loading = false;
    this.refreshing = false;
    this.updateFailed = false;
    this.lastUpdated = new Date();
    this.cdr.markForCheck();
  }

  trackGym(index: number, gym: PlatformGym): number {
    return gym.id;
  }

  checkStorage(): void {
    this.api.post<{ message: string }>('/admin/storage/check', {}).subscribe({
      next: (result) => {
        this.ui.success(result.message);
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }

  failed(error: unknown, background = false): void {
    this.loading = false;
    this.refreshing = false;
    this.updateFailed = true;
    if (!background) {
      this.ui.error(error);
    }
    this.cdr.markForCheck();
  }

  searchGyms(): void {
    this.offset = 0;
    this.load();
  }

  next(direction: number): void {
    this.offset = Math.max(
      0,
      this.offset + direction * (this.page === 'audit' ? 30 : 20),
    );
    this.load();
  }

  openPlan(plan?: PlatformPlan): void {
    this.editingPlanId = plan?.id || null;
    this.planForm = this.emptyPlan();
    if (plan) {
      this.planForm = {
        slug: plan.slug,
        name: plan.name,
        description: plan.description,
        price: Number(plan.price),
        currency: plan.currency,
        duration_days: plan.duration_days,
        member_limit: plan.member_limit,
        coach_limit: plan.coach_limit,
        features: plan.features.slice(),
        is_active: plan.is_active,
        sort_order: plan.sort_order,
        version: plan.version,
        reason: '',
      };
    }
    this.featuresText = this.planForm.features.join('\n');
    this.showPlan = true;
  }

  savePlan(): void {
    if (this.saving) {
      return;
    }
    this.saving = true;
    this.planForm.features = this.featuresText
      .split('\n')
      .map((line) => line.trim())
      .filter((line) => line.length > 0);
    const request = this.editingPlanId
      ? this.api.patch('/admin/plans/' + this.editingPlanId, this.planForm)
      : this.api.post('/admin/plans', this.planForm);
    request.subscribe({
      next: () => {
        this.saving = false;
        this.showPlan = false;
        this.ui.success(
          'Platform plan saved. Existing payment requests keep their quoted terms.',
        );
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

  markRead(notification: AppNotification): void {
    this.api
      .patch('/notifications/' + notification.id + '/read', {})
      .subscribe({
        next: () => {
          notification.is_read = true;
          this.ui.success('Notification marked as read.');
          this.cdr.markForCheck();
        },
        error: (error) => {
          this.ui.error(error);
          this.cdr.markForCheck();
        },
      });
  }

  actionLabel(value: string): string {
    return value.replace(/[._]/g, ' ');
  }
}
