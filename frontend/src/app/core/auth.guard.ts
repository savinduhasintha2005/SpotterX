import { inject } from "@angular/core";
import { CanActivateFn, Router } from "@angular/router";
import { HttpErrorResponse } from "@angular/common/http";
import { catchError, map, of } from "rxjs";
import { AuthService } from "./auth.service";

export const authGuard: CanActivateFn = (route, state) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const adminRoute = state.url.startsWith("/admin");
  return auth.ensureUser().pipe(
    map((user) => {
      if (adminRoute && user.role !== "platform_admin") {
        return router.createUrlTree([auth.homeFor(user)]);
      }
      if (!adminRoute && user.role === "platform_admin") {
        return router.createUrlTree(["/admin"]);
      }
      if (user.role !== "platform_admin") {
        if (!user.gym_id && route.routeConfig?.path !== "onboarding") {
          return router.createUrlTree(["/onboarding"]);
        }
        if (user.gym_id && route.routeConfig?.path === "onboarding") {
          return router.createUrlTree([auth.homeFor(user)]);
        }
        if (
          user.gym_id &&
          !user.can_access_gym &&
          !route.data["allowInactive"]
        ) {
          return router.createUrlTree([
            user.role === "owner" ? "/subscription" : "/access",
          ]);
        }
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
      return of(router.createUrlTree([adminRoute ? "/admin/login" : "/login"]));
    }),
  );
};
