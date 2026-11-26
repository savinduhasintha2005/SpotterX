import { Component, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterOutlet } from '@angular/router';
import { catchError, distinctUntilChanged, map, of, switchMap } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Gym } from '../../models/models';
import notifications from '../../pages/notifications/notifications.preview.json';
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
  // TODO: Read the unread count from /api/v1/notifications/summary.
  protected readonly unread = notifications.filter((item) => !item.is_read).length;
}
