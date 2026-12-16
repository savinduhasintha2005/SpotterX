import { DatePipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { forkJoin } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { UiService } from '../../core/ui.service';

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

@Component({
  imports: [DatePipe],
  selector: 'app-notifications',
  templateUrl: './notifications.component.html',
  styleUrl: './notifications.component.scss',
})
export class NotificationsComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly ui = inject(UiService);

  protected readonly notifications = signal<NotificationItem[]>([]);
  protected readonly unreadCount = signal(0);
  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly busy = signal(false);

  ngOnInit(): void {
    this.loadInbox();
  }

  protected loadInbox(): void {
    this.loading.set(true);
    this.error.set(null);

    forkJoin({
      list: this.api.get<NotificationItem[] | { items: NotificationItem[] }>('/notifications'),
      summary: this.api.get<{ unread: number }>('/notifications/summary'),
    }).subscribe({
      next: ({ list, summary }) => {
        const items = Array.isArray(list) ? list : (list?.items ?? []);
        this.notifications.set(items);
        this.unreadCount.set(summary?.unread ?? items.filter((n) => !n.is_read).length);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Could not load notifications. Please try again.');
        this.loading.set(false);
      },
    });
  }

  protected markRead(item: NotificationItem): void {
    if (item.is_read || this.busy()) return;
    this.error.set(null);
    this.busy.set(true);
    this.api.patch<unknown>(`/notifications/${item.id}/read`, {}).subscribe({
      next: () => {
        this.notifications.update((list) =>
          list.map((n) => (n.id === item.id ? { ...n, is_read: true } : n)),
        );
        this.unreadCount.update((c) => Math.max(0, c - 1));
        this.ui.changed.next();
        this.busy.set(false);
      },
      error: () => {
        this.error.set('Could not mark notification as read.');
        this.busy.set(false);
      },
    });
  }

  protected markAllRead(): void {
    if (this.unreadCount() === 0 || this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    this.api.post<unknown>('/notifications/read-all', {}).subscribe({
      next: () => {
        this.notifications.update((list) => list.map((n) => ({ ...n, is_read: true })));
        this.unreadCount.set(0);
        this.ui.changed.next();
        this.busy.set(false);
      },
      error: () => {
        this.error.set('Could not mark all notifications as read.');
        this.busy.set(false);
      },
    });
  }
}
