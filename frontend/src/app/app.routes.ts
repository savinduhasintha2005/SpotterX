import { Routes } from '@angular/router';
import { authRoutes } from './pages/auth/auth.routes';
import { workspaceRoutes } from './layout/workspace.routes';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'login' },
  ...authRoutes,
  ...workspaceRoutes,
  {
    path: '**',
    loadComponent: () =>
      import('./pages/not-found/not-found.component').then((page) => page.NotFoundComponent),
  },
];
