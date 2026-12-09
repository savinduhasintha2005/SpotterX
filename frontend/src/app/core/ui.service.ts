import { Injectable, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { Subject } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class UiService {
  readonly notification = signal<{ message: string; type: string } | null>(null);
  changed = new Subject<void>();
  gymChanged = new Subject<void>();
  private timer?: ReturnType<typeof setTimeout>;

  success(message: string): void {
    this.show(message, 'success');
    this.changed.next();
  }

  error(error: unknown): void {
    this.show(errorMessage(error), 'error');
  }

  show(message: string, type: string): void {
    this.notification.set({ message, type });
    clearTimeout(this.timer);
    this.timer = setTimeout(() => {
      this.dismiss();
    }, 7000);
  }

  dismiss(): void {
    clearTimeout(this.timer);
    this.notification.set(null);
  }
}

export function errorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    const detail = error.error?.detail;
    if (typeof detail === 'string' && detail) return detail;
    if (typeof detail?.message === 'string' && detail.message) return detail.message;
    if (Array.isArray(detail)) {
      const message = detail
        .map((item: { msg?: string } | null) => item?.msg)
        .join(' ')
        .trim();
      if (message) return message;
    }
    if ([0, 502, 503, 504].includes(error.status)) {
      return 'SpotterX could not be reached. Check your connection and try again.';
    }
  }
  return 'Something went wrong. Please try again.';
}

export function localDate(value = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Colombo',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(value);
}

export function initials(name: string): string {
  return name
    .split(' ')
    .filter((part) => part.length > 0)
    .slice(0, 2)
    .map((part) => part[0])
    .join('');
}
