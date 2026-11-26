import { isDevMode } from '@angular/core';
import { Routes } from '@angular/router';

const loadCoaches = () =>
  import('./pages/coaches/coaches.component').then((page) => page.CoachesComponent);

export const routes: Routes = [
  {
    // Local preview uses the owner shell and sample data. Add ?api=true to exercise the API.
    path: 'coaches',
    canMatch: [
      (_route, _segments, snapshot) => isDevMode() && snapshot.queryParamMap.get('api') !== 'true',
    ],
    loadComponent: () =>
      import('./layout/shell/shell.component').then((layout) => layout.ShellComponent),
    children: [{ path: '', loadComponent: loadCoaches, data: { preview: true } }],
  },
  { path: 'coaches', loadComponent: loadCoaches },
];
