import { Component, DestroyRef, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink, Router } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/ui.service';
import { StatusBadgeComponent } from '../../shared/status-badge.component';

interface GymAccess {
  gym_name: string;
  contact_phone: string;
  status: string;
  has_access: boolean;
  note: string;
}

@Component({
  selector: 'app-access',
  imports: [RouterLink, StatusBadgeComponent],
  template: `
    <header class="page-heading">
      <h1>Gym access<span class="lime">.</span></h1>
    </header>
    <section class="panel">
      @if (loading()) {
        <p role="status">Checking your gym access…</p>
      } @else if (error()) {
        <p role="alert">{{ error() }}</p>
      } @else if (access(); as data) {
        <h2>{{ data.gym_name }}</h2>
        <app-status [status]="data.status"></app-status>
        <p>{{ data.note || 'Your gym owner can review the platform subscription.' }}</p>
        @if (data.contact_phone) {
          <a class="text-link" [href]="'tel:' + data.contact_phone">Call your gym</a>
        }
      }
      <div class="modal-actions">
        <a class="button secondary" routerLink="/support">Help &amp; Support</a>
        <button class="button primary" type="button" [disabled]="loading()" (click)="load()">
          Check access again
        </button>
      </div>
    </section>
  `,
})
export class AccessComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  protected readonly access = signal<GymAccess | null>(null);
  protected readonly loading = signal(false);
  protected readonly error = signal('');

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.error.set('');
    this.api
      .get<GymAccess>('/platform/access')
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (data) => {
          this.access.set(data);
          this.loading.set(false);
          if (!this.auth.user) return;
          const user = {
            ...this.auth.user,
            can_access_gym: data.has_access,
            subscription_status: data.status,
          };
          this.auth.updateUser(user);
          if (data.has_access) void this.router.navigate([this.auth.homeFor(user)]);
        },
        error: (err: unknown) => {
          this.error.set(errorMessage(err));
          this.loading.set(false);
        },
      });
  }
}
