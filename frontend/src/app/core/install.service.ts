import { Injectable, signal } from '@angular/core';

interface InstallPrompt extends Event {
  prompt(): Promise<void>;
  userChoice: Promise<{ outcome: string }>;
}

@Injectable({ providedIn: 'root' })
export class InstallService {
  readonly offer = signal<InstallPrompt | null>(null);
  readonly installed = signal(
    window.matchMedia('(display-mode: standalone)').matches ||
      !!(navigator as Navigator & { standalone?: boolean }).standalone,
  );

  constructor() {
    window.addEventListener('beforeinstallprompt', (event) => {
      event.preventDefault();
      this.offer.set(event as InstallPrompt);
    });
    window.addEventListener('appinstalled', () => {
      this.offer.set(null);
      this.installed.set(true);
    });
  }

  async prompt() {
    const event = this.offer();
    this.offer.set(null);
    if (event) {
      try {
        await event.prompt();
        await event.userChoice;
      } catch {
        /* The browser menu remains available if the prompt expires. */
      }
    }
  }
}
