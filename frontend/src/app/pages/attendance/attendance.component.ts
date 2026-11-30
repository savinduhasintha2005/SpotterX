import { AvatarComponent } from "../../shared/avatar.component";
import { Component, OnDestroy, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { forkJoin, of, Subscription, Subject, debounceTime } from "rxjs";
import { ApiService } from "../../core/api.service";
import { AuthService } from "../../core/auth.service";
import { UiService, localDate, initials } from "../../core/ui.service";
import { Attendance, Dashboard, PageResult } from "../../models/models";
import { downloadCsv } from "../../core/csv";
import { IconComponent } from "../../shared/icon.component";
import { ChartComponent } from "../../shared/chart.component";

@Component({
  selector: "app-attendance",
  standalone: true,
  imports: [
    AvatarComponent,
    CommonModule,
    FormsModule,
    IconComponent,
    ChartComponent,
  ],
  templateUrl: "./attendance.component.html",
})
export class AttendanceComponent implements OnInit, OnDestroy {
  entries: Attendance[] = [];
  dashboard: Dashboard | null = null;
  loading = true;
  checkingIn = false;
  search = "";
  dateFilter = "";
  today = localDate();
  initials = initials;
  total = 0;
  offset = 0;
  readonly pageSize = 50;
  exporting = false;
  private request?: Subscription;
  private searchChanges = new Subject<void>();
  private searchSubscription?: Subscription;

  constructor(
    private api: ApiService,
    public auth: AuthService,
    private ui: UiService,
  ) {}

  ngOnInit(): void {
    this.searchSubscription = this.searchChanges
      .pipe(debounceTime(250))
      .subscribe(() => this.filterChanged());
    this.load();
  }

  private get query(): string {
    return `/attendance?search=${encodeURIComponent(this.search)}${this.dateFilter ? "&visit_date=" + this.dateFilter : ""}`;
  }

  load(refreshSummary = false): void {
    this.request?.unsubscribe();
    this.loading = true;
    this.request = forkJoin({
      entries: this.api.get<PageResult<Attendance>>(
        `${this.query}&limit=${this.pageSize}&offset=${this.offset}`,
      ),
      dashboard:
        this.dashboard && !refreshSummary
          ? of(this.dashboard)
          : this.api.get<Dashboard>("/dashboard?summary=true"),
    }).subscribe({
      next: (data) => {
        this.entries = data.entries.items;
        this.total = data.entries.total;
        this.dashboard = data.dashboard;
        this.loading = false;
      },
      error: (error) => {
        this.loading = false;
        this.ui.error(error);
      },
    });
  }

  get filtered(): Attendance[] {
    return this.entries;
  }

  searchChanged(): void {
    this.searchChanges.next();
  }

  filterChanged(): void {
    this.offset = 0;
    this.load();
  }

  clearDate(): void {
    this.dateFilter = "";
    this.filterChanged();
  }

  changePage(direction: number): void {
    this.offset = Math.max(0, this.offset + direction * this.pageSize);
    this.load();
  }

  checkIn(): void {
    if (this.checkingIn) {
      return;
    }
    this.checkingIn = true;
    this.api.post("/attendance/check-in", {}).subscribe({
      next: () => {
        this.checkingIn = false;
        this.ui.success("Checked in. Make today a good one!");
        this.load(true);
      },
      error: (error) => {
        this.checkingIn = false;
        this.ui.error(error);
      },
    });
  }

  export(): void {
    if (this.exporting) return;
    this.exporting = true;
    this.api.all<Attendance>(this.query, 500).subscribe({
      next: (entries) => {
        this.exporting = false;
        downloadCsv("spotterx-attendance-" + this.today + ".csv", [
          ["Member", "Date", "Checked in at"],
          ...entries.map((entry) => [
            entry.member_name,
            entry.visit_date,
            entry.checked_in_at,
          ]),
        ]);
      },
      error: (error) => {
        this.exporting = false;
        this.ui.error(error);
      },
    });
  }

  ngOnDestroy(): void {
    this.request?.unsubscribe();
    this.searchSubscription?.unsubscribe();
  }
}
