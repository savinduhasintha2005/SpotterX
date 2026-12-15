import { Routes } from '@angular/router';
import { environment } from '../../../environments/environment';
import { authGuard } from '../../core/auth.guard';
import { AuthComponent } from './auth.component';

const loadOnboarding = () =>
  import('../onboarding/onboarding.component').then((page) => page.OnboardingComponent);

const isAdminPortal = environment.portalMode === 'admin';

export const authRoutes: Routes = isAdminPortal
  ? [{ path: 'admin/login', component: AuthComponent, data: { adminPortal: true } }]
  : [
      { path: 'login', component: AuthComponent },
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
