import { InstallService } from './core/install.service';
import { AppConfigService } from './core/app-config.service';
import { Component, inject, signal } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { UiService } from './core/ui.service';
import { IconComponent } from './shared/icon.component';

@Component({
  imports: [RouterOutlet, IconComponent],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
  host: {
    '(window:online)': 'online.set(true)',
    '(window:offline)': 'online.set(false)',
  },
})
export class App {
  private readonly install = inject(InstallService);
  protected readonly config = inject(AppConfigService);
  protected readonly ui = inject(UiService);
  protected readonly online = signal(navigator.onLine);
}
