import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, OnInit } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { UiService, localDate } from '../../core/ui.service';
import { Workout } from '../../models/models';
import { IconComponent } from '../../shared/icon.component';

interface CalendarDay {
  iso: string;
  dayNumber: number;
  inMonth: boolean;
  isToday: boolean;
  workouts: Workout[];
}

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

function formatIso(year: number, monthIndex: number, day: number): string {
  const dt = new Date(Date.UTC(year, monthIndex, day));
  return dt.toISOString().slice(0, 10);
}

@Component({
  selector: 'app-calendar',
  standalone: true,
  imports: [CommonModule, RouterLink, IconComponent],
  templateUrl: './calendar.component.html',
  styleUrl: './calendar.component.scss',
})
export class CalendarComponent implements OnInit, OnDestroy {
  readonly weekdays = WEEKDAYS;
  readonly today = localDate();

  viewYear = Number(this.today.slice(0, 4));
  viewMonth = Number(this.today.slice(5, 7)) - 1; // 0-based
  selectedDate = this.today;
  days: CalendarDay[] = [];
  workouts: Workout[] = [];
  loading = true;
  visibleFrom = '';
  visibleTo = '';

  private request?: Subscription;

  constructor(
    private api: ApiService,
    public auth: AuthService,
    private ui: UiService,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    this.buildAndLoad();
  }

  get monthLabel(): string {
    return `${MONTHS[this.viewMonth]} ${this.viewYear}`;
  }

  get isMember(): boolean {
    return this.auth.user?.role === 'member';
  }

  get selectedDayWorkouts(): Workout[] {
    return this.days.find((d) => d.iso === this.selectedDate)?.workouts ?? [];
  }

  get completedInView(): number {
    return this.workouts.filter((w) => w.completed).length;
  }

  shiftMonth(delta: number): void {
    const dt = new Date(Date.UTC(this.viewYear, this.viewMonth + delta, 1));
    this.viewYear = dt.getUTCFullYear();
    this.viewMonth = dt.getUTCMonth();
    this.selectedDate = formatIso(this.viewYear, this.viewMonth, 1);
    this.buildAndLoad();
  }

  goToToday(): void {
    this.viewYear = Number(this.today.slice(0, 4));
    this.viewMonth = Number(this.today.slice(5, 7)) - 1;
    this.selectedDate = this.today;
    this.buildAndLoad();
  }

  selectDay(day: CalendarDay): void {
    this.selectedDate = day.iso;
    if (!day.inMonth) {
      this.viewYear = Number(day.iso.slice(0, 4));
      this.viewMonth = Number(day.iso.slice(5, 7)) - 1;
      this.buildAndLoad();
    }
  }

  private buildGrid(): void {
    const firstOfMonth = new Date(Date.UTC(this.viewYear, this.viewMonth, 1));
    // Convert Sunday=0..Saturday=6 to Monday=0..Sunday=6
    const startOffset = (firstOfMonth.getUTCDay() + 6) % 7;
    const daysInMonth = new Date(
      Date.UTC(this.viewYear, this.viewMonth + 1, 0),
    ).getUTCDate();
    const totalCells = Math.ceil((startOffset + daysInMonth) / 7) * 7;

    const grid: CalendarDay[] = [];
    for (let idx = 0; idx < totalCells; idx++) {
      const dayNum = idx - startOffset + 1;
      const dt = new Date(Date.UTC(this.viewYear, this.viewMonth, dayNum));
      const iso = dt.toISOString().slice(0, 10);
      grid.push({
        iso,
        dayNumber: dt.getUTCDate(),
        inMonth: dt.getUTCMonth() === this.viewMonth,
        isToday: iso === this.today,
        workouts: [],
      });
    }
    this.days = grid;
    this.visibleFrom = grid[0].iso;
    this.visibleTo = grid[grid.length - 1].iso;
  }

  private buildAndLoad(): void {
    this.buildGrid();
    this.request?.unsubscribe();
    this.loading = true;
    this.cdr.markForCheck();

    const path = `/workouts?date_from=${this.visibleFrom}&date_to=${this.visibleTo}&details=false`;
    this.request = this.api.all<Workout>(path, 100).subscribe({
      next: (items) => {
        this.workouts = items;
        const grouped = new Map<string, Workout[]>();
        for (const workout of items) {
          const list = grouped.get(workout.scheduled_date) ?? [];
          list.push(workout);
          grouped.set(workout.scheduled_date, list);
        }
        this.days = this.days.map((day) => ({
          ...day,
          workouts: grouped.get(day.iso) ?? [],
        }));
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.loading = false;
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }

  ngOnDestroy(): void {
    this.request?.unsubscribe();
  }
}
