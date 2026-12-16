import { DatePipe } from '@angular/common';
import { Component, DestroyRef, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { UiService, errorMessage } from '../../core/ui.service';
import { Member, PageResult, ScheduleRequest } from '../../models/models';
import { FoldSendComponent } from '../../shared/fold-send.component';

@Component({
  imports: [DatePipe, FoldSendComponent, FormsModule, RouterLink],
  selector: 'app-schedule-requests',
  templateUrl: './schedule-requests.component.html',
})
export class ScheduleRequestsComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly ui = inject(UiService);
  private readonly endpoint = '/notifications/schedule-requests';

  protected readonly role = inject(AuthService).user?.role;
  protected readonly profile = signal<Member | null>(null);
  protected readonly result = signal<PageResult<ScheduleRequest>>({ items: [], total: 0 });
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly profileError = signal('');
  protected readonly busy = signal(false);
  protected readonly pageSize = 20;
  protected offset = 0;
  protected draft = { goal: '', days_per_week: 3, notes: '' };

  ngOnInit(): void {
    this.load();
    if (this.role === 'member') this.loadProfile();
  }

  protected loadProfile(): void {
    this.profileError.set('');
    this.api
      .get<Member>('/members/me')
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (profile) => this.profile.set(profile),
        error: (err: unknown) => this.profileError.set(errorMessage(err)),
      });
  }

  protected load(offset = this.offset): void {
    this.loading.set(true);
    this.error.set('');
    this.api
      .get<PageResult<ScheduleRequest>>(`${this.endpoint}?limit=${this.pageSize}&offset=${offset}`)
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

  protected readonly requestSchedule = async (): Promise<void> => {
    const profile = this.profile();
    if (!profile?.coach_id || this.busy()) return;
    this.busy.set(true);
    try {
      await firstValueFrom(
        this.api
          .post(this.endpoint, {
            ...this.draft,
            gym_id: profile.gym_id,
            coach_id: profile.coach_id,
          })
          .pipe(takeUntilDestroyed(this.destroyRef)),
      );
      this.draft = { goal: '', days_per_week: 3, notes: '' };
      this.busy.set(false);
      this.load(0);
      this.ui.success('Schedule request sent to your coach.');
    } catch (err: unknown) {
      this.busy.set(false);
      this.ui.error(err);
      throw err;
    }
  };

  protected decide(requestId: number, status: 'accepted' | 'declined'): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.api
      .patch(this.endpoint + '/' + requestId, { status })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.busy.set(false);
          this.load();
          this.ui.success('Schedule request ' + status + '.');
        },
        error: (err: unknown) => {
          this.busy.set(false);
          this.ui.error(err);
        },
      });
  }
}
