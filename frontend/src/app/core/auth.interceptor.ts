import { HttpInterceptorFn, HttpErrorResponse } from "@angular/common/http";
import { inject } from "@angular/core";
import { Router } from "@angular/router";
import { catchError, throwError } from "rxjs";
import { AuthService } from "./auth.service";
import { AppConfigService } from "./app-config.service";

export const authInterceptor: HttpInterceptorFn = (request, next) => {
  if (!request.url.startsWith("/api/v1")) {
    return next(request);
  }
  const auth = inject(AuthService);
  const router = inject(Router);
  // Angular's built-in XSRF support adds the readable anti-CSRF token header.
  // The authentication cookie itself remains HttpOnly and cannot be read here.
  const config = inject(AppConfigService);
  const cookie = document.cookie
    .split("; ")
    .find((item) => item.startsWith(config.csrfCookieName + "="));
  let secured = request.clone({ withCredentials: true });
  if (auth.user?.role === "owner" && auth.user.gym_id) {
    secured = secured.clone({
      setHeaders: { "X-SpotterX-Gym": String(auth.user.gym_id) },
    });
  }
  if (cookie && !["GET", "HEAD", "OPTIONS"].includes(request.method)) {
    secured = secured.clone({
      setHeaders: {
        "X-XSRF-TOKEN": decodeURIComponent(
          cookie.substring(config.csrfCookieName.length + 1),
        ),
      },
    });
  }
  return next(secured).pipe(
    catchError((error: HttpErrorResponse) => {
      const publicAuth =
        request.url.includes("/auth/login") ||
        request.url.includes("/auth/admin/login") ||
        request.url.includes("/auth/register-owner");
      if (
        error.status === 401 &&
        !publicAuth &&
        !request.url.endsWith("/auth/me")
      ) {
        auth.clearSession(router.url.startsWith("/admin"));
      }
      if (
        error.status === 409 &&
        error.error?.detail?.code === "branch_changed"
      ) {
        router.navigate(["/branches"]);
      }
      if (
        error.status === 403 &&
        error.error?.detail?.code === "subscription_required"
      ) {
        router.navigate([
          auth.user?.role === "owner" ? "/subscription" : "/access",
        ]);
      }
      return throwError(() => error);
    }),
  );
};
