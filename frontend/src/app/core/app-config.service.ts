import { Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class AppConfigService {
  readonly error = signal('');
  testing = false;
  csrfCookieName = 'XSRF-TOKEN';
  constructor(private http: HttpClient) {}
  async load(): Promise<void> {
    try {
      const config = await firstValueFrom(
        this.http.get<{ testing: boolean; csrf_cookie_name: string }>('/api/v1/platform/config', {
          timeout: 5000,
        }),
      );
      if (
        typeof config?.testing !== 'boolean' ||
        typeof config.csrf_cookie_name !== 'string' ||
        !/^[A-Za-z0-9_-]{1,128}$/.test(config.csrf_cookie_name)
      )
        throw new Error();
      this.error.set('');
      this.testing = config.testing;
      this.csrfCookieName = config.csrf_cookie_name;
    } catch {
      this.error.set('Account configuration is unavailable. Check the API connection and retry.');
    }
  }
}
