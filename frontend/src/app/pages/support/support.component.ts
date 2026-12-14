import { DatePipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';

export interface SupportReply {
  id: number;
  message: string;
  sender_name?: string;
  created_at: string;
}

export interface SupportTicket {
  id: number;
  subject: string;
  message: string;
  status: string;
  created_at: string;
  replies?: SupportReply[];
}

@Component({
  imports: [DatePipe, FormsModule],
  selector: 'app-support',
  styleUrl: './support.component.scss',
  templateUrl: './support.component.html',
})
export class SupportComponent implements OnInit {
  private readonly api = inject(ApiService);

  protected readonly tickets = signal<SupportTicket[]>([]);
  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly submitError = signal<string | null>(null);
  protected readonly busy = signal(false);

  protected subject = '';
  protected message = '';
  protected replyDrafts: Record<number, string> = {};

  ngOnInit(): void {
    this.loadTickets();
  }

  protected loadTickets(): void {
    this.loading.set(true);
    this.error.set(null);
    this.api.get<SupportTicket[] | { items: SupportTicket[] }>('/support/tickets').subscribe({
      next: (res) => {
        const items = Array.isArray(res) ? res : (res?.items ?? []);
        this.tickets.set(items);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Could not load support conversations. Please try again.');
        this.loading.set(false);
      },
    });
  }

  protected submitTicket(): void {
    const subject = this.subject.trim();
    const message = this.message.trim();
    if (!subject || !message) {
      this.submitError.set('Please enter both a subject and a message.');
      return;
    }

    this.busy.set(true);
    this.submitError.set(null);
    this.api.post<SupportTicket>('/support/tickets', { subject, message }).subscribe({
      next: (created) => {
        this.tickets.update((list) => [created, ...list]);
        this.subject = '';
        this.message = '';
        this.busy.set(false);
      },
      error: () => {
        this.submitError.set('Could not submit support request. Please try again.');
        this.busy.set(false);
      },
    });
  }

  protected sendReply(ticket: SupportTicket): void {
    const text = (this.replyDrafts[ticket.id] ?? '').trim();
    if (!text || this.busy()) return;

    this.busy.set(true);
    this.submitError.set(null);
    this.api
      .post<SupportReply>(`/support/tickets/${ticket.id}/replies`, { message: text })
      .subscribe({
        next: (reply) => {
          this.tickets.update((list) =>
            list.map((t) =>
              t.id === ticket.id ? { ...t, replies: [...(t.replies ?? []), reply] } : t,
            ),
          );
          this.replyDrafts[ticket.id] = '';
          this.busy.set(false);
        },
        error: () => {
          this.submitError.set('Could not send reply. Please try again.');
          this.busy.set(false);
        },
      });
  }
}
