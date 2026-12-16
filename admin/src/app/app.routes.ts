import { Route, Routes } from '@angular/router';
import { AuthComponent } from '@spotterx/pages/auth/auth.component';
import { adminGuard } from './admin.guard';

const loadAdminPage = () => import('./pages/admin.component').then((page) => page.AdminComponent);

const adminWorkspaceRoute: Route = {
  path: 'admin',
  canActivate: [adminGuard],
  canActivateChild: [adminGuard],
  loadComponent: () =>
    import('./pages/admin-shell.component').then((page) => page.AdminShellComponent),
  children: [
    {
      path: '',
      data: { page: 'overview' },
      loadComponent: loadAdminPage,
    },
    {
      path: 'gyms',
      data: { page: 'gyms' },
      loadComponent: loadAdminPage,
    },
    {
      path: 'gyms/:id',
      loadComponent: () =>
        import('./pages/admin-gym.component').then((page) => page.AdminGymComponent),
    },
    {
      path: 'payments',
      data: { page: 'payments' },
      loadComponent: loadAdminPage,
    },
    {
      path: 'plans',
      data: { page: 'plans' },
      loadComponent: loadAdminPage,
    },
    {
      path: 'audit',
      data: { page: 'audit' },
      loadComponent: loadAdminPage,
    },
    {
      path: 'notifications',
      data: { page: 'notifications' },
      loadComponent: loadAdminPage,
    },
    {
      path: 'support',
      loadComponent: () =>
        import('@spotterx/pages/support/support.component').then((page) => page.SupportComponent),
    },
    {
      path: 'settings',
      loadComponent: () =>
        import('@spotterx/pages/profile/profile.component').then((page) => page.ProfileComponent),
    },
  ],
};

const loadStatusPage = () =>
  import('@spotterx/pages/not-found/not-found.component').then((page) => page.NotFoundComponent);

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'admin' },
  { path: 'admin/login', component: AuthComponent, data: { adminPortal: true } },
  adminWorkspaceRoute,
  {
    path: 'offline',
    data: { offline: true, signIn: '/admin/login' },
    loadComponent: loadStatusPage,
  },
  { path: '**', data: { signIn: '/admin/login' }, loadComponent: loadStatusPage },
];
