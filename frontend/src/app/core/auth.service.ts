// frontend/src/app/core/auth.service.ts (Logout & Session Invalidation)
import { Injectable } from "@angular/core";
import { Router } from "@angular/router";

@Injectable({ providedIn: "root" })
export class AuthService {
  user: any;
  sessionVersion = 0;
  pendingUser: any;
  checkedAt = 0;
  api: any;
  userSubject: any;

  constructor(private router: Router) {}

  homeFor(user: any): string {
    if (user?.role === "platform_admin") return "/admin";
    if (!user?.gym_id) return "/onboarding";
    if (!user?.can_access_gym) return user?.role === "owner" ? "/subscription" : "/access";
    return "/dashboard";
  }

  clearSession(admin = false): void {
    ++this.sessionVersion;
    this.pendingUser = undefined;
    this.checkedAt = 0;
    this.api.clearPending();
    this.userSubject.next(null);
    this.router.navigate([admin ? "/admin/login" : "/login"]);
  }

  logout(): void {
    const admin = this.user?.role === "platform_admin";
    this.api.post("/auth/logout", {}).subscribe({
      next: () => this.clearSession(admin),
      error: () => this.clearSession(admin),
    });
  }
}
