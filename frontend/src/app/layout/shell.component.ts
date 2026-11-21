// frontend/src/app/layout/shell.component.ts (Shell Definition & Lifecycle)
import { Component, OnDestroy, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { RouterLink, RouterLinkActive, RouterOutlet } from "@angular/router";
import { Subscription, auditTime } from "rxjs";
import { AuthService } from "../core/auth.service";
import { ApiService } from "../core/api.service";
import { UiService, initials } from "../core/ui.service";
import { Gym } from "../models/models";
import { AvatarComponent } from "../shared/avatar.component";
import { PwaService } from "../core/pwa.service";
import { IconComponent } from "../shared/icon.component";

interface NavigationItem {
  label: string;
  path: string;
  icon: string;
}

@Component({
  selector: "app-shell",
  standalone: true,
  imports: [
    CommonModule,
    RouterLink,
    RouterLinkActive,
    RouterOutlet,
    IconComponent,
    AvatarComponent,
  ],
  templateUrl: "./shell.component.html",
})
export class ShellComponent implements OnInit, OnDestroy {
  mobileOpen = false;
  gym: Gym | null = null;
  unread = 0;
  navigation: NavigationItem[] = [];
  initials = initials;
  private changes?: Subscription;
  private gymChanges?: Subscription;
  private refreshTimer?: ReturnType<typeof setInterval>;

  constructor(
    public auth: AuthService,
    private api: ApiService,
    private ui: UiService,
    public pwa: PwaService,
  ) {}

  ngOnInit(): void {
    this.navigation = this.getNavigation();
    this.loadGym();
    this.refreshNotifications();
    this.changes = this.ui.changed.pipe(auditTime(150)).subscribe(() => {
      this.refreshNotifications();
    });
    this.gymChanges = this.ui.gymChanged.subscribe(() => this.loadGym());
    this.refreshTimer = setInterval(() => {
      if (!document.hidden) this.refreshNotifications();
    }, 60000);
  }

  getNavigation(): NavigationItem[] {
    return [];
  }

  loadGym(): void {
    this.api.get<Gym>("/gyms/me").subscribe({
      next: (gym) => (this.gym = gym),
      error: (error) => this.ui.error(error),
    });
  }

  refreshNotifications(): void {
    this.api.get<{ unread: number }>("/notifications/summary").subscribe({
      next: (result) => (this.unread = result.unread),
      error: () => {
        this.unread = 0;
      },
    });
  }

  ngOnDestroy(): void {
    this.changes?.unsubscribe();
    this.gymChanges?.unsubscribe();
    clearInterval(this.refreshTimer);
  }
}
