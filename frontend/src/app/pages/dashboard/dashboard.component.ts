import { AvatarComponent } from "../../shared/avatar.component";
import { ChangeDetectorRef, Component, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { RouterLink } from "@angular/router";
import { AuthService } from "../../core/auth.service";
import { ApiService } from "../../core/api.service";
import { UiService, initials, localDate } from "../../core/ui.service";
import { Dashboard, Member } from "../../models/models";
import { IconComponent } from "../../shared/icon.component";
import { ChartComponent } from "../../shared/chart.component";

interface StatCard {
  label: string;
  value: number;
  icon: string;
  hint: string;
  money?: boolean;
}

@Component({
  selector: "app-dashboard",
  standalone: true,
  imports: [
    AvatarComponent,
    CommonModule,
    RouterLink,
    IconComponent,
    ChartComponent,
  ],
  templateUrl: "./dashboard.component.html",
  styleUrl: "./dashboard.component.scss",
})
export class DashboardComponent implements OnInit {
  data: Dashboard | null = null;
  profile: Member | null = null;
  today = localDate();
  initials = initials;
  loading = true;
  failed = false;
  checkingIn = false;
  checkedInToday = false;

  constructor(
    public auth: AuthService,
    private api: ApiService,
    private ui: UiService,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading = true;
    this.failed = false;
    this.cdr.markForCheck();
    this.api.get<Dashboard>("/dashboard").subscribe({
      next: (data) => {
        this.data = data;
        this.profile = data.member_profile || null;
        if (data.metrics?.["checked_in"]) {
          this.checkedInToday = true;
        }
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.loading = false;
        this.failed = true;
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }

  get firstName(): string {
    return this.auth.user?.name.split(" ")[0] || "";
  }

  get totalMembersCount(): number {
    const m = this.data?.metrics || {};
    return m["total_members"] ?? m["active_members"] ?? 0;
  }

  get paidMembersCount(): number {
    const m = this.data?.metrics || {};
    if (m["paid_members"] !== undefined) return m["paid_members"];
    return Math.max(0, this.totalMembersCount - (m["unpaid_members"] ?? 0));
  }

  get unpaidMembersCount(): number {
    return this.data?.metrics?.["unpaid_members"] ?? 0;
  }

  get expiredMembersCount(): number {
    return this.data?.metrics?.["expired_members"] ?? 0;
  }

  get isCheckedIn(): boolean {
    return !!(this.data?.metrics?.["checked_in"] || this.checkedInToday);
  }

  get stats(): StatCard[] {
    const m = this.data?.metrics || {};
    if (this.auth.user?.role === "owner") {
      return [
        {
          label: "Total members",
          value: m["total_members"] ?? 0,
          icon: "users",
          hint: (m["active_members"] ?? 0) + " active in your community",
        },
        {
          label: "Monthly revenue",
          value: m["monthly_revenue"] ?? 0,
          icon: "wallet",
          hint: "Recorded payments this month",
          money: true,
        },
        {
          label: "Today's check-ins",
          value: m["today_visits"] ?? 0,
          icon: "activity",
          hint: "Showing up. Getting stronger.",
        },
        {
          label: "Payments to review",
          value: m["unpaid_members"] ?? 0,
          icon: "card",
          hint: (m["expired_members"] ?? 0) + " memberships have expired",
        },
      ];
    }
    if (this.auth.user?.role === "coach") {
      return [
        {
          label: "My members",
          value: m["active_members"] ?? 0,
          icon: "users",
          hint: "People on your coaching roster",
        },
        {
          label: "Workouts completed",
          value: m["completed_workouts"] ?? 0,
          icon: "dumbbell",
          hint: "This month, across your members",
        },
        {
          label: "Average consistency",
          value: m["consistency"] ?? 0,
          icon: "chart",
          hint: "Workout completion in the last 30 days",
        },
        {
          label: "Schedule requests",
          value: m["pending_requests"] ?? 0,
          icon: "calendar",
          hint: "Ready for your attention",
        },
      ];
    }
    return [
      {
        label: "Gym visits",
        value: m["monthly_visits"] ?? 0,
        icon: "calendar",
        hint: "Every visit counts · this month",
      },
      {
        label: "Workouts completed",
        value: m["completed_workouts"] ?? 0,
        icon: "dumbbell",
        hint: "Getting closer to your goals",
      },
      {
        label: "Workout streak",
        value: m["streak"] ?? 0,
        icon: "flame",
        hint: "Consecutive workout days",
      },
      {
        label: "Consistency",
        value: m["consistency"] ?? 0,
        icon: "chart",
        hint: "Last 30 days · keep going",
      },
    ];
  }

  checkIn(): void {
    if (this.checkingIn) {
      return;
    }
    this.checkingIn = true;
    this.cdr.markForCheck();
    this.api.post("/attendance/check-in", {}).subscribe({
      next: () => {
        this.checkingIn = false;
        this.checkedInToday = true;
        this.ui.success("You are checked in. Have a great session!");
        this.load();
      },
      error: (error) => {
        this.checkingIn = false;
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }
}
