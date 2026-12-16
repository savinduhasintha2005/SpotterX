import { isDevMode } from '@angular/core';
import { Routes } from '@angular/router';
import { authGuard } from '../core/auth.guard';

const loadSupport = () =>
  import('../pages/support/support.component').then((page) => page.SupportComponent);

const loadSubscription = () =>
  import('../pages/subscription/subscription.component').then((page) => page.SubscriptionComponent);

export const workspaceRoutes: Routes = [
  {
    path: 'coaches/preview',
    canMatch: [() => isDevMode()],
    data: { preview: true },
    loadComponent: () =>
      import('../pages/coaches/coaches.component').then((page) => page.CoachesComponent),
  },
  {
    path: '',
    canActivateChild: [authGuard],
    loadComponent: () =>
      import('./account-shell.component').then((layout) => layout.AccountShellComponent),
    children: [
      {
        path: 'subscription',
        data: { roles: ['owner'], allowInactive: true },
        loadComponent: loadSubscription,
      },
      {
        path: 'access',
        data: { allowInactive: true },
        loadComponent: () =>
          import('../pages/subscription/access.component').then((page) => page.AccessComponent),
      },
      {
        path: 'subscription/application',
        data: { roles: ['owner'], allowInactive: true, editApplication: true },
        loadComponent: () =>
          import('../pages/onboarding/onboarding.component').then((page) => page.OnboardingComponent),
      },
      {
        path: 'branches',
        data: { roles: ['owner'], allowInactive: true },
        loadComponent: () =>
          import('../pages/branches/branches.component').then((page) => page.BranchesComponent),
      },
    ],
  },
  {
    path: 'admin',
    canActivate: [authGuard],
    canActivateChild: [authGuard],
    data: { roles: ['platform_admin'] },
    loadComponent: () =>
      import('../pages/platform-admin/admin-shell.component').then(
        (page) => page.AdminShellComponent,
      ),
    children: [
      {
        path: '',
        data: { page: 'overview' },
        loadComponent: () =>
          import('../pages/platform-admin/admin.component').then(
            (page) => page.AdminComponent,
          ),
      },
      {
        path: 'gyms',
        data: { page: 'gyms' },
        loadComponent: () =>
          import('../pages/platform-admin/admin.component').then(
            (page) => page.AdminComponent,
          ),
      },
      {
        path: 'gyms/:id',
        loadComponent: () =>
          import('../pages/platform-admin/admin-gym.component').then(
            (page) => page.AdminGymComponent,
          ),
      },
      {
        path: 'payments',
        data: { page: 'payments' },
        loadComponent: () =>
          import('../pages/platform-admin/admin.component').then(
            (page) => page.AdminComponent,
          ),
      },
      {
        path: 'plans',
        data: { page: 'plans' },
        loadComponent: () =>
          import('../pages/platform-admin/admin.component').then(
            (page) => page.AdminComponent,
          ),
      },
      {
        path: 'audit',
        data: { page: 'audit' },
        loadComponent: () =>
          import('../pages/platform-admin/admin.component').then(
            (page) => page.AdminComponent,
          ),
      },
      {
        path: 'notifications',
        data: { page: 'notifications' },
        loadComponent: () =>
          import('../pages/platform-admin/admin.component').then(
            (page) => page.AdminComponent,
          ),
      },
      {
        path: 'support',
        loadComponent: loadSupport,
      },
      {
        path: 'settings',
        loadComponent: () =>
          import('../pages/profile/profile.component').then(
            (page) => page.ProfileComponent,
          ),
      },
    ],
  },
  {
    path: '',
    canActivateChild: [authGuard],
    loadComponent: () => import('./shell/shell.component').then((layout) => layout.ShellComponent),
    children: [
      {
        path: 'dashboard',
        loadComponent: () =>
          import('../pages/dashboard/dashboard.component').then((page) => page.DashboardComponent),
      },
      {
        path: 'members',
        data: { roles: ['owner', 'coach'] },
        loadComponent: () =>
          import('../pages/members/members.component').then((page) => page.MembersComponent),
      },
      {
        path: 'coaches',
        data: { roles: ['owner'] },
        loadComponent: () =>
          import('../pages/coaches/coaches.component').then((page) => page.CoachesComponent),
      },
      {
        path: 'settings',
        data: { allowInactive: true },
        loadComponent: () =>
          import('../pages/profile/profile.component').then((page) => page.ProfileComponent),
      },
      {
        path: 'notifications',
        loadComponent: () =>
          import('../pages/notifications/notifications.component').then(
            (page) => page.NotificationsComponent,
          ),
      },
      {
        path: 'schedule-requests',
        loadComponent: () =>
          import('../pages/schedule-requests/schedule-requests.component').then(
            (page) => page.ScheduleRequestsComponent,
          ),
      },
      {
        path: 'support',
        data: { allowInactive: true },
        loadComponent: loadSupport,
      },
      {
        path: 'reports',
        data: { roles: ['owner'] },
        loadComponent: () =>
          import('../pages/reports/reports.component').then(
            (page) => page.ReportsComponent,
          ),
      },
      {
        path: 'attendance',
        loadComponent: () =>
          import('../pages/attendance/attendance.component').then(
            (page) => page.AttendanceComponent,
          ),
      },
      {
        path: 'progress',
        loadComponent: () =>
          import('../pages/progress/progress.component').then((page) => page.ProgressComponent),
      },
      {
        path: 'calendar',
        data: { roles: ['owner', 'coach', 'member'] },
        loadComponent: () =>
          import('../pages/calendar/calendar.component').then((page) => page.CalendarComponent),
      },
      {
        path: 'workouts',
        data: { roles: ['owner', 'coach', 'member'] },
        loadComponent: () =>
          import('../pages/workouts/workouts.component').then((page) => page.WorkoutsComponent),
      },
      {
        path: 'workouts/:id',
        data: { roles: ['owner', 'coach', 'member'] },
        loadComponent: () =>
          import('../pages/workouts/workout-session.component').then(
            (page) => page.WorkoutSessionComponent,
          ),
      },
      {
        path: 'memberships',
        data: { roles: ['owner', 'member'] },
        loadComponent: () =>
          import('../pages/billing/billing.component').then(
            (page) => page.BillingComponent,
          ),
      },
      {
        path: 'payments',
        data: { roles: ['owner'], payments: true },
        loadComponent: () =>
          import('../pages/billing/billing.component').then(
            (page) => page.BillingComponent,
          ),
      },
      {
        path: 'exercise-packs',
        data: { roles: ['owner', 'coach'] },
        loadComponent: () =>
          import('../pages/exercise-packs/exercise-packs.component').then(
            (page) => page.ExercisePacksComponent,
          ),
      },
      {
        path: 'exercises',
        data: { roles: ['owner', 'coach', 'member'] },
        loadComponent: () =>
          import('../pages/exercises/exercises.component').then(
            (page) => page.ExercisesComponent,
          ),
      },
    ],
  },
];
