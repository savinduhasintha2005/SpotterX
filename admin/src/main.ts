import { bootstrapApplication } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { App } from '@spotterx/app';
import { appProviders } from '@spotterx/core/app.providers';
import { routes } from './app/app.routes';

bootstrapApplication(App, { providers: [...appProviders, provideRouter(routes)] }).catch((error) =>
  console.error(error),
);
