import { isDevMode } from '@angular/core';
import { bootstrapApplication } from '@angular/platform-browser';
import { appConfig } from './app/app.config';
import { App } from './app/app';

bootstrapApplication(App, appConfig)
  .then(() => {
    if (!isDevMode() && 'serviceWorker' in navigator) {
      navigator.serviceWorker.register('/offline-worker.js').catch((err) => {
        console.warn('Could not register the offline page.', err);
      });
    }
  })
  .catch((err) => console.error(err));
