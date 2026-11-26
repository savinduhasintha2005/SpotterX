import { Injectable } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { firstValueFrom } from "rxjs";

@Injectable({ providedIn: "root" })
export class AppConfigService {
  testing = false;
  csrfCookieName = "XSRF-TOKEN";
  constructor(private http: HttpClient) {}
  async load(): Promise<void> {
    try {
      const config = await firstValueFrom(
        this.http.get<{ testing: boolean; csrf_cookie_name: string }>(
          "/api/v1/platform/config",
        ),
      );
      this.testing = config.testing;
      this.csrfCookieName = config.csrf_cookie_name;
    } catch {
      // The login shell can still render and explain a connection failure.
    }
  }
}
