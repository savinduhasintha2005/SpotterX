import { Component } from "@angular/core";
import { TestBed } from "@angular/core/testing";
import { provideRouter, Router } from "@angular/router";
import { HttpErrorResponse } from "@angular/common/http";
import { of, throwError } from "rxjs";
import { AuthService } from "./auth.service";
import { authGuard } from "./auth.guard";
import { User } from "../models/models";

@Component({
  standalone: true,
  template: "",
})
class TestPage {}

describe("authGuard", () => {
  let user: User;
  let serviceUnavailable = false;

  beforeEach(async () => {
    user = {
      id: 1,
      gym_id: null,
      avatar_seed: "owner",
      avatar_style: "initials",
      can_access_gym: false,
      subscription_status: null,
      name: "Gym Owner",
      email: "owner@example.com",
      role: "owner",
      phone: "",
      is_active: true,
      joined_on: "2026-01-01T00:00:00Z",
    };
    serviceUnavailable = false;
    const auth = {
      ensureUser: vi.fn(() =>
        serviceUnavailable
          ? throwError(() => new HttpErrorResponse({ status: 0 }))
          : of(user),
      ),
      homeFor: vi.fn(() => "/dashboard"),
    };

    await TestBed.configureTestingModule({
      imports: [TestPage],
      providers: [
        provideRouter([
          {
            path: "onboarding",
            component: TestPage,
            canActivate: [authGuard],
            data: { allowInactive: true, roles: ["owner"] },
          },
          { path: "dashboard", component: TestPage },
          { path: "login", component: TestPage },
          { path: "offline", redirectTo: "login" },
        ]),
        { provide: AuthService, useValue: auth },
      ],
    }).compileComponents();
  });

  it("allows an owner without a gym to open onboarding", async () => {
    const router = TestBed.inject(Router);

    await router.navigateByUrl("/onboarding");

    expect(router.url).toBe("/onboarding");
  });

  it("redirects an owner who already has a gym away from onboarding", async () => {
    user.gym_id = 12;
    user.can_access_gym = true;
    const router = TestBed.inject(Router);

    await router.navigateByUrl("/onboarding");

    expect(router.url).toBe("/dashboard");
  });

  it("sends an unavailable session check back to login", async () => {
    serviceUnavailable = true;
    const router = TestBed.inject(Router);

    await router.navigateByUrl("/onboarding");

    expect(router.url).toBe("/login");
  });
});
