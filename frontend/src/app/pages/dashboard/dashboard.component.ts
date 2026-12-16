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
import { ShinyTextComponent } from "../../shared/shiny-text.component";

import { MembershipDonutComponent } from "./membership-donut.component";
import { DashboardOverviewComponent } from "./dashboard-overview.component";

@Component({
  selector: "app-dashboard",
  standalone: true,
  imports: [
    AvatarComponent,
    CommonModule,
    RouterLink,
    IconComponent,
    ChartComponent,
    ShinyTextComponent,
    DashboardOverviewComponent,
    MembershipDonutComponent,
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
    this.api.get<Dashboard>("/dashboard/summary").subscribe({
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

  get isCheckedIn(): boolean {
    return !!(this.data?.metrics?.["checked_in"] || this.checkedInToday);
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
