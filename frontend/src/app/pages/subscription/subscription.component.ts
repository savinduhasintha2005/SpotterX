import { Component, inject } from '@angular/core';
import { TitleCasePipe } from '@angular/common';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { catchError, map, of, startWith } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/ui.service';
import { GymDetail } from '../../models/platform.models';

@Component({
  imports: [RouterLink, TitleCasePipe],
  selector: 'app-subscription',
  templateUrl: './subscription.component.html',
  styleUrl: './subscription.component.scss',
})
export class SubscriptionComponent {
  private readonly auth = inject(AuthService);
  protected readonly owner = this.auth.user?.role === 'owner';
  protected readonly status = this.auth.user?.subscription_status;
  protected readonly access = this.auth.user?.can_access_gym;
  protected readonly application = toSignal(
    this.owner
      ? inject(ApiService)
          .get<GymDetail>('/platform/me')
          .pipe(
            map((detail) => ({ detail, error: '', loading: false })),
            catchError((error: unknown) =>
              of({ detail: null, error: errorMessage(error), loading: false }),
            ),
            startWith({ detail: null, error: '', loading: true }),
          )
      : of({ detail: null, error: '', loading: false }),
    { requireSync: true },
  );
}
