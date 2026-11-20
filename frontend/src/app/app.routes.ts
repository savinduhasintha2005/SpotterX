
import { Routes } from '@angular/router';

export const routes: Routes = [

  {
    path: 'coaches',
    loadComponent: () =>
      import('./pages/coaches/coaches.component')
        .then(page => page.CoachesComponent)
  }
];
