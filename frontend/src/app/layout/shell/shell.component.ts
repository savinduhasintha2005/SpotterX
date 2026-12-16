import { Component, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterOutlet } from '@angular/router';
import { catchError, distinctUntilChanged, filter, map, merge, of, switchMap, timer } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Gym } from '../../models/models';
import { UiService } from '../../core/ui.service';
import { NavbarComponent } from '../navbar/navbar.component';
import { SidebarComponent } from '../sidebar/sidebar.component';

@Component({
  selector: 'app-shell',
  imports: [NavbarComponent, RouterOutlet, SidebarComponent],
  styleUrl: './shell.component.scss',
  templateUrl: './shell.component.html',
})
export class ShellComponent {
  private readonly api = inject(ApiService);
  protected readonly auth = inject(AuthService);
  private readonly ui = inject(UiService);

  protected readonly mobileOpen = signal(false);
  protected readonly user = toSignal(this.auth.userChanges);
  protected readonly gymName = toSignal(
    this.auth.userChanges.pipe(
      map((user) => user?.gym_id),
      distinctUntilChanged(),
      switchMap((gymId) =>
        gymId
          ? this.api.get<Gym>('/gyms/me').pipe(
              map((gym) => gym.name),
              catchError(() => of('Your gym')),
            )
          : of('Your gym'),
      ),
    ),
    { initialValue: 'Your gym' },
  );
  protected readonly unread = toSignal(
    merge(
      this.auth.userChanges,
      this.ui.changed,
      timer(60_000, 60_000).pipe(filter(() => navigator.onLine && !document.hidden)),
    ).pipe(
      switchMap(() =>
        this.auth.user
          ? this.api.get<{ unread_count: number }>('/notifications/unread-count').pipe(
              map(({ unread_count }) => unread_count),
              catchError(() => of(0)),
            )
          : of(0),
      ),
    ),
    { initialValue: 0 },
  );
}
