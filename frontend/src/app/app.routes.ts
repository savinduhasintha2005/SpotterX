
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
  },
];
