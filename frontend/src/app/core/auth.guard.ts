import { inject } from "@angular/core";
import { CanActivateFn, Router } from "@angular/router";
import { HttpErrorResponse } from "@angular/common/http";
import { catchError, map, of } from "rxjs";
import { AuthService } from "./auth.service";

export const authGuard: CanActivateFn = (route) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  return auth.ensureUser().pipe(
    map((user) => {
      if (user.role === "platform_admin") {
        return router.createUrlTree(["/login"]);
      }
      if (!user.gym_id && route.routeConfig?.path !== "onboarding") {
        return router.createUrlTree(["/onboarding"]);
      }
      if (user.gym_id && route.routeConfig?.path === "onboarding") {
        return router.createUrlTree([auth.homeFor(user)]);
      }
      if (user.gym_id && !user.can_access_gym && !route.data["allowInactive"]) {
        return router.createUrlTree([
          user.role === "owner" ? "/subscription" : "/access",
        ]);
      }
      const roles: string[] | undefined = route.data["roles"];
      if (roles && !roles.includes(user.role)) {
        return router.createUrlTree([auth.homeFor(user)]);
      }
      return true;
    }),
    catchError((error: HttpErrorResponse) => {
      if (error.status === 0 || error.status >= 500) {
        return of(router.createUrlTree(["/offline"]));
      }
      return of(router.createUrlTree(["/login"]));
    }),
  );
};
