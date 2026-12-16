import { provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  ApplicationConfig,
  inject,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
} from '@angular/core';
import { AppConfigService } from './app-config.service';
import { authInterceptor } from './auth.interceptor';

export const appProviders: ApplicationConfig['providers'] = [
  provideBrowserGlobalErrorListeners(),
  provideAppInitializer(() => inject(AppConfigService).load()),
  provideHttpClient(withInterceptors([authInterceptor])),
];
