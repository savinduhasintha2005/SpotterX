import { ApplicationConfig } from '@angular/core';
import { provideRouter } from '@angular/router';
import { routes } from './app.routes';
import { appProviders } from './core/app.providers';

export const appConfig: ApplicationConfig = {
  providers: [...appProviders, provideRouter(routes)],
};
