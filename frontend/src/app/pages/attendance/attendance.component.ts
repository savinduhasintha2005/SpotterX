import { DatePipe } from '@angular/common';
import { Component, DestroyRef, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/ui.service';
import { Attendance, PageResult } from '../../models/models';

@Component({
  imports: [DatePipe, FormsModule],
  selector: 'app-attendance',
  styleUrl: './attendance.component.scss',
  templateUrl: './attendance.component.html',
})
export class AttendanceComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly destroyRef = inject(DestroyRef);
  protected readonly personal = inject(AuthService).user?.role === 'member';
  protected readonly result = signal<PageResult<Attendance>>({ items: [], total: 0 });
  protected readonly loading = signal(false);
  protected readonly error = signal('');
  protected readonly pageSize = 25;
  protected offset = 0;
  protected fromDate = '';
  protected toDate = '';
  protected search = '';
  private request?: Subscription;
  private applied = { fromDate: '', toDate: '', search: '' };

  ngOnInit(): void {
    this.applyFilters();
  }

  protected applyFilters(): void {
    if (this.fromDate && this.toDate && this.fromDate > this.toDate) {
      this.error.set('The end date must be on or after the start date.');
      return;
    }
    this.applied = { fromDate: this.fromDate, toDate: this.toDate, search: this.search.trim() };
    this.load(0);
  }

  protected load(offset: number): void {
    this.request?.unsubscribe();
    this.error.set('');
    const params = new URLSearchParams({ limit: String(this.pageSize), offset: String(offset) });
    const { fromDate, toDate, search } = this.applied;
    if (fromDate) params.set('from_date', fromDate);
    if (toDate) params.set('to_date', toDate);
    if (search) params.set('search', search);
    this.loading.set(true);
    this.request = this.api
      .get<PageResult<Attendance>>('/attendance?' + params)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (rows) => {
          this.offset = offset;
          this.result.set(rows);
          this.loading.set(false);
        },
        error: (err: unknown) => {
          this.error.set(errorMessage(err));
          this.loading.set(false);
        },
      });
  }
}
