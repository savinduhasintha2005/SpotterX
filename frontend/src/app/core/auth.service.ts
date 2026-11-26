import { Injectable } from "@angular/core";
import { Router } from "@angular/router";
import {
  BehaviorSubject,
  Observable,
  of,
  tap,
  finalize,
  shareReplay,
} from "rxjs";
import { ApiService } from "./api.service";
import { LoginResult, User, PortalRole } from "../models/models";

@Injectable({ providedIn: "root" })
export class AuthService {
  private userSubject = new BehaviorSubject<User | null>(null);
  private checkedAt = 0;
  private pendingUser?: Observable<User>;
  private sessionVersion = 0;
  userChanges = this.userSubject.asObservable();
  constructor(
    private api: ApiService,
    private router: Router,
  ) {
    // Remove v1 browser tokens. Authentication now uses an HttpOnly session.
    sessionStorage.removeItem("spotterx_token");
  }
  get user(): User | null {
    return this.userSubject.value;
  }
  login(
    email: string,
    password: string,
    admin = false,
    role?: PortalRole,
  ): Observable<LoginResult> {
    return this.api
      .post<LoginResult>(admin ? "/auth/admin/login" : "/auth/login", {
        email: email,
        password: password,
        ...(!admin && role ? { role } : {}),
      })
      .pipe(tap((result) => this.saveLogin(result)));
  }
  register(
    name: string,
    email: string,
    password: string,
  ): Observable<LoginResult> {
    return this.api
      .post<LoginResult>("/auth/register-owner", {
        name: name,
        email: email,
        password: password,
      })
      .pipe(tap((result) => this.saveLogin(result)));
  }
  saveLogin(result: LoginResult): void {
    this.updateUser(result.user);
  }
  loadUser(): Observable<User> {
    if (this.pendingUser) return this.pendingUser;
    const version = this.sessionVersion;
    const request = this.api.get<User>("/auth/me").pipe(
      tap((user) => {
        if (version === this.sessionVersion) {
          this.checkedAt = Date.now();
          this.userSubject.next(user);
        }
      }),
      finalize(() => {
        if (this.pendingUser === request) this.pendingUser = undefined;
      }),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
    this.pendingUser = request;
    return request;
  }
  ensureUser(): Observable<User> {
    // API endpoints still check authorization on every request. Route guards
    // can share the recent account result instead of blocking every click.
    return this.user && Date.now() - this.checkedAt < 60000
      ? of(this.user)
      : this.loadUser();
  }
  updateUser(user: User): void {
    ++this.sessionVersion;
    this.pendingUser = undefined;
    this.api.clearPending();
    this.checkedAt = Date.now();
    this.userSubject.next(user);
  }
  homeFor(user: User): string {
    if (user.role === "platform_admin") {
      return "/admin";
    }
    if (!user.gym_id) {
      return "/onboarding";
    }
    if (!user.can_access_gym) {
      return user.role === "owner" ? "/subscription" : "/access";
    }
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
