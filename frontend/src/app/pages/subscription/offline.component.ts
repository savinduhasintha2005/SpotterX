import { Component } from "@angular/core";
import { RouterLink } from "@angular/router";
import { IconComponent } from "../../shared/icon.component";

@Component({
  selector: "app-offline",
  standalone: true,
  imports: [RouterLink, IconComponent],
  template: `<div class="onboarding">
    <img src="assets/brand/logo.svg" alt="SpotterX" />
    <section class="panel empty-state">
      <app-icon name="activity"></app-icon>
      <h2>Let’s get you connected.</h2>
      <p style="margin-top:20px">
        SpotterX could not reach the service. Check your connection and try
        again. Private gym records and payment receipts are never cached for
        offline access.
      </p>
      <a class="button primary" routerLink="/dashboard"
        >Try my workspace again<app-icon name="arrow"></app-icon></a
      ><a
        class="text-link"
        style="display:flex;justify-content:center;margin-top:18px"
        routerLink="/admin"
        >Platform administrator</a
      >
    </section>
  </div>`,
})
export class OfflineComponent {}
