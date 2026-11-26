// frontend/src/app/layout/account-shell.component.ts (Focused Account Shell)
import { Component } from "@angular/core";
import { CommonModule } from "@angular/common";
import { RouterLink, RouterOutlet } from "@angular/router";
import { AuthService } from "../core/auth.service";
import { IconComponent } from "../shared/icon.component";

@Component({
  selector: "app-account-shell",
  standalone: true,
  imports: [CommonModule, RouterLink, RouterOutlet, IconComponent],
  template: `<div class="subscription-workspace">
    <header class="subscription-header">
      <a [routerLink]="auth.user ? auth.homeFor(auth.user) : '/login'">
        <img src="assets/brand/logo.svg" alt="SpotterX" />
      </a>
      <nav>
        <a
          *ngIf="auth.user"
          class="button secondary small"
          [routerLink]="auth.homeFor(auth.user)"
        >
          <app-icon name="chevron-left"></app-icon>My workspace
        </a>
        <button
          class="icon-button"
          (click)="auth.logout()"
          aria-label="Sign out"
        >
          <app-icon name="logout"></app-icon>
        </button>
      </nav>
    </header>
    <main class="subscription-main"><router-outlet></router-outlet></main>
  </div>`,
})
export class AccountShellComponent {
  constructor(public auth: AuthService) {}
}
