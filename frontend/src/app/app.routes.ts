
import { Routes } from '@angular/router';
import { authGuard } from './core/auth.guard';
import { AuthComponent } from './pages/auth/auth.component';

export const routes: Routes = [
  {
    path: '',
    redirectTo: 'login',
    pathMatch: 'full',
  },
  {
    path: 'admin/login',
    component: AuthComponent,
    data: { adminPortal: true },
  },
  {
    path: 'admin',
    loadComponent: () =>
      import('./pages/platform-admin/platform-admin.component').then(
        (page) => page.PlatformAdminComponent,
      ),
    canActivate: [authGuard],
    data: { roles: ['platform_admin'] },
  },
  {
    path: 'login',
    component: AuthComponent,
  },
  {
    path: 'onboarding',
    loadComponent: () =>
      import('./pages/onboarding/onboarding.component').then(
        (page) => page.OnboardingComponent,
      ),
    canActivate: [authGuard],
    data: { allowInactive: true, roles: ['owner'] },
  },
  {
    path: 'dashboard',
    loadComponent: () =>
      import('./pages/dashboard/dashboard.component').then(
        (page) => page.DashboardComponent,
      ),
    canActivate: [authGuard],
    data: { roles: ['owner', 'coach', 'member'] },
  },
  {
    path: 'subscription',
    loadComponent: () =>
      import('./pages/subscription/subscription.component').then(
        (page) => page.SubscriptionComponent,
      ),
    canActivate: [authGuard],
    data: { allowInactive: true, roles: ['owner'] },
  },
  {
    path: 'access',
    loadComponent: () =>
      import('./pages/subscription/subscription.component').then(
        (page) => page.SubscriptionComponent,
      ),
    canActivate: [authGuard],
    data: { allowInactive: true },
  },
  {
    path: 'offline',
    redirectTo: 'login',
  },
  {
    path: '**',
    loadComponent: () =>
      import('./pages/not-found/not-found.component').then(
        (page) => page.NotFoundComponent,
      ),
import { isDevMode } from '@angular/core';
import { Routes } from '@angular/router';
import { MembersComponent } from './pages/members/members.component';

declare const authGuard: any;

// frontend/src/app/app.routes.ts (Route Protection & Shell Layout Mapping)
export const routes: Routes = [
  // Master shell wraps authenticated feature routes
  {
    path: "",
    loadComponent: () =>
      import("./layout/shell.component").then((page) => page.ShellComponent),
    canActivate: [authGuard],
    canActivateChild: [authGuard],
    children: [
      { path: "", redirectTo: "dashboard", pathMatch: "full" },
      {
        path: "dashboard",
        loadComponent: () =>
          import("./pages/dashboard/dashboard.component").then((m) => m.DashboardComponent),
      },
      {
        path: "members",
        loadComponent: () =>
          import("./pages/members/members.component").then((m) => m.MembersComponent),
        data: { roles: ["owner", "coach"] }, // Staff only
      },
      {
        path: "coaches",
        loadComponent: () =>
          import("./pages/coaches/coaches.component").then((m) => m.CoachesComponent),
        data: { roles: ["owner"] }, // Owner only
      },
      {
        path: "workouts",
        loadComponent: () =>
          import("./pages/workouts/workouts.component").then((m) => m.WorkoutsComponent),
      },
      {
        path: "progress",
        loadComponent: () =>
          import("./pages/progress/progress.component").then((m) => m.ProgressComponent),
      },
      {
        path: "calendar",
        loadComponent: () =>
          import("./pages/workouts/calendar.component").then((m) => m.CalendarComponent),
        data: { roles: ["member"] }, // Member only
      },
      {
        path: "reports",
        loadComponent: () =>
          import("./pages/reports/reports.component").then((m) => m.ReportsComponent),
        data: { roles: ["owner"] }, // Owner only
      },
    ],
  },
];
