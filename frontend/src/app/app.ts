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
  protected readonly ui = inject(UiService);
  protected readonly online = signal(navigator.onLine);
}
