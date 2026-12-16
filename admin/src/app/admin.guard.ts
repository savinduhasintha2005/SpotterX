import { HttpErrorResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService } from '@spotterx/core/auth.service';
import { catchError, map, of } from 'rxjs';

export const adminGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const signIn = router.createUrlTree(['/admin/login']);

  return auth.ensureUser().pipe(
    map((user) => (user.role === 'platform_admin' ? true : signIn)),
    catchError((error: HttpErrorResponse) =>
      of(error.status === 0 || error.status >= 500 ? router.createUrlTree(['/offline']) : signIn),
    ),
  );
};
