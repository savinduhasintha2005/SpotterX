import { Routes } from '@angular/router';
import { environment } from '../environments/environment';
import { authRoutes } from './pages/auth/auth.routes';
import { workspaceRoutes } from './layout/workspace.routes';

export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    redirectTo: environment.portalMode === 'admin' ? 'admin' : 'login',
  },
  ...authRoutes,
  ...workspaceRoutes,
  {
    path: 'offline',
    loadComponent: () =>
      import('./pages/subscription/offline.component').then((page) => page.OfflineComponent),
  },
  {
    path: '**',
    loadComponent: () =>
      import('./pages/not-found/not-found.component').then((page) => page.NotFoundComponent),
  },
];
