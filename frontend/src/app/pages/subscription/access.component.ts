import { Component, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { Router } from "@angular/router";
import { ApiService } from "../../core/api.service";
import { AuthService } from "../../core/auth.service";
import { UiService } from "../../core/ui.service";
import { IconComponent } from "../../shared/icon.component";
import { StatusBadgeComponent } from "../../shared/status-badge.component";

@Component({
  selector: "app-access",
  standalone: true,
  imports: [CommonModule, IconComponent, StatusBadgeComponent],
  template: `<div class="onboarding">
    <img src="assets/brand/logo.svg" alt="SpotterX" />
    <section class="panel empty-state">
      <app-icon name="shield"></app-icon>
      <h2>Your gym’s workspace needs a little attention.</h2>
      <p style="margin-top:18px">
        Your gym owner can review the platform subscription. Your personal
        workout and fitness records are preserved.
      </p>
      <app-status [status]="status"></app-status>
      <p style="margin-top:18px">{{ note }}</p>
      <a *ngIf="phone" class="text-link" [href]="'tel:' + phone"
        >Contact {{ gymName }}</a
      >
      <div class="modal-actions" style="justify-content:center">
        <button class="button primary" (click)="load()">
          Check access again</button
        ><button class="button secondary" (click)="auth.logout()">
          Sign out
        </button>
      </div>
    </section>
  </div>`,
})
export class AccessComponent implements OnInit {
  status = "pending";
  note = "";
  phone = "";
  gymName = "your gym";
  constructor(
    public auth: AuthService,
    private api: ApiService,
    private router: Router,
    private ui: UiService,
  ) {}
  ngOnInit(): void {
    this.load();
  }
  load(): void {
    this.api
      .get<{
        gym_name: string;
        contact_phone: string;
        status: string;
        has_access: boolean;
        note: string;
      }>("/platform/access")
      .subscribe({
        next: (data) => {
          this.status = data.status;
          this.note = data.note;
          this.phone = data.contact_phone;
          this.gymName = data.gym_name;
          if (this.auth.user) {
            this.auth.updateUser({
              ...this.auth.user,
              can_access_gym: data.has_access,
              subscription_status: data.status,
            });
          }
          if (data.has_access) {
            this.router.navigate(["/dashboard"]);
          }
        },
        error: (error) => this.ui.error(error),
      });
  }
}
