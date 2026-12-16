import { DatePipe } from '@angular/common';
import { Component, DestroyRef, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { UiService, errorMessage } from '../../core/ui.service';
import { PageResult, Ticket } from '../../models/models';
import { FoldSendComponent } from '../../shared/fold-send.component';

@Component({
  imports: [DatePipe, FoldSendComponent, FormsModule],
  selector: 'app-support',
  styleUrl: './support.component.scss',
  templateUrl: './support.component.html',
})
export class SupportComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthService);
  private readonly ui = inject(UiService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly onPlatform = this.auth.user?.role === 'platform_admin';
  protected readonly canReply = this.onPlatform || this.auth.user?.role === 'owner';
  protected readonly result = signal<PageResult<Ticket>>({ items: [], total: 0 });
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly submitError = signal('');
  protected readonly busy = signal(false);
  protected readonly pageSize = 20;

  protected offset = 0;
  protected subject = '';
  protected message = '';
  protected replyDrafts: Record<number, string> = {};
  private readonly replySenders = new Map<number, () => Promise<void>>();

  ngOnInit(): void {
    this.loadTickets();
  }

  protected loadTickets(offset = this.offset): void {
    this.loading.set(true);
    this.error.set('');
    this.api
      .get<PageResult<Ticket>>(`/notifications/support?limit=${this.pageSize}&offset=${offset}`)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (result) => {
          this.offset = offset;
          this.result.set(result);
          this.loading.set(false);
        },
        error: (err: unknown) => {
          this.error.set(errorMessage(err));
          this.loading.set(false);
        },
      });
  }

  protected readonly submitTicket = async (): Promise<void> => {
    if (this.busy()) return;
    const subject = this.subject.trim();
    const message = this.message.trim();
    if (!subject || !message) {
      this.submitError.set('Enter a subject and a message.');
      throw new Error('Enter a subject and a message.');
    }
    this.busy.set(true);
    this.submitError.set('');
    try {
      await firstValueFrom(
        this.api
          .post('/notifications/support', { subject, message, gym_id: this.auth.user?.gym_id })
          .pipe(takeUntilDestroyed(this.destroyRef)),
      );
      this.subject = '';
      this.message = '';
      this.busy.set(false);
      this.loadTickets(0);
      this.ui.success('Support request sent.');
    } catch (err: unknown) {
      this.submitError.set(errorMessage(err));
      this.busy.set(false);
      throw err;
    }
  };

  protected replyHandlerFor(ticket: Ticket): () => Promise<void> {
    let handler = this.replySenders.get(ticket.id);
    if (!handler) {
      handler = () => this.sendReply(ticket);
      this.replySenders.set(ticket.id, handler);
    }
    return handler;
  }

  protected async sendReply(ticket: Ticket): Promise<void> {
    const reply = this.replyDrafts[ticket.id]?.trim();
    if (!reply || this.busy()) return;
    this.busy.set(true);
    try {
      await firstValueFrom(
        this.api
          .post(`/notifications/support/${ticket.id}/reply`, { reply })
          .pipe(takeUntilDestroyed(this.destroyRef)),
      );
      delete this.replyDrafts[ticket.id];
      this.busy.set(false);
      this.loadTickets();
      this.ui.success('Reply sent.');
    } catch (err: unknown) {
      this.ui.error(err);
      this.busy.set(false);
      throw err;
    }
  }
}
