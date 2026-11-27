import { Routes } from '@angular/router';
import { authGuard } from '../../core/auth.guard';
import { AuthComponent } from './auth.component';

const loadOnboarding = () =>
  import('../onboarding/onboarding.component').then((page) => page.OnboardingComponent);

export const authRoutes: Routes = [
  { path: 'login', component: AuthComponent },
  { path: 'admin/login', component: AuthComponent, data: { adminPortal: true } },
  {
    path: 'onboarding',
    loadComponent: loadOnboarding,
    canActivate: [authGuard],
    data: { allowInactive: true, roles: ['owner'] },
  },
  {
    path: 'branches/new',
    loadComponent: loadOnboarding,
    canActivate: [authGuard],
    data: { allowInactive: true, roles: ['owner'], newBranch: true },
  },
  {
    path: 'offline',
    loadComponent: () =>
      import('../not-found/not-found.component').then((page) => page.NotFoundComponent),
    data: { offline: true },
  },
];
