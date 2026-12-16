import {
  AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  NgZone,
  effect,
  inject,
  input,
  viewChild,
} from '@angular/core';

export type CountUpEasing = 'linear' | 'easeOut' | 'easeInOut';

@Component({
  selector: 'app-count-up',
  standalone: true,
  template: `<span #valueEl class="count-up-text" (mouseenter)="onMouseEnter()"></span>`,
  styles: [
    `
      :host {
        display: inline-block;
        font-variant-numeric: tabular-nums;
      }

      .count-up-text {
        display: inline-block;
        font-variant-numeric: tabular-nums;
      }
    `,
  ],
})
export class CountUpComponent implements AfterViewInit {
  private readonly ngZone = inject(NgZone);
  private readonly destroyRef = inject(DestroyRef);
  private readonly hostRef = inject(ElementRef<HTMLElement>);

  readonly from = input(0);
  readonly to = input.required<number>();
  readonly mode = input<'count' | 'step'>('count');
  readonly easing = input<CountUpEasing>('easeOut');
  readonly format = input<'standard' | 'compact'>('standard');
  readonly separator = input(',');
  readonly decimals = input(0);
  readonly prefix = input('');
  readonly suffix = input('');
  readonly direction = input<'up' | 'down'>('up');
  readonly duration = input(1);
  readonly delay = input(0);
  readonly trigger = input<'view' | 'mount' | 'hover'>('view');
  readonly replayOnHover = input(true);

  private readonly valueEl = viewChild.required<ElementRef<HTMLSpanElement>>('valueEl');

  private rafId: number | null = null;
  private delayTimer?: ReturnType<typeof setTimeout>;
  private observer?: IntersectionObserver;
  private viewReady = false;
  private hasPlayed = false;
  private isAnimating = false;
  private destroyed = false;

  private readonly reducedMotion =
    typeof window !== 'undefined' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  constructor() {
    effect(() => {
      // Re-run animation if target bounds change after view init.
      this.from();
      this.to();
      this.direction();
      if (this.viewReady && this.hasPlayed) {
        this.play();
      }
    });

    this.destroyRef.onDestroy(() => {
      this.destroyed = true;
      this.cancelTimers();
      this.observer?.disconnect();
    });
  }

  ngAfterViewInit(): void {
    this.viewReady = true;
    const { start, end } = this.bounds();
    this.renderValue(this.reducedMotion ? end : start);

    if (this.reducedMotion) {
      this.hasPlayed = true;
      return;
    }

    const trig = this.trigger();
    if (trig === 'mount') {
      this.play();
    } else if (trig === 'view') {
      this.setupViewObserver();
    }
  }

  protected onMouseEnter(): void {
    if (this.trigger() === 'hover' || (this.replayOnHover() && !this.isAnimating)) {
      this.play();
    }
  }

  public play(): void {
    if (!this.viewReady || this.destroyed) {
      return;
    }

    this.cancelTimers();
    const { start, end } = this.bounds();

    if (this.reducedMotion || this.duration() <= 0) {
      this.hasPlayed = true;
      this.isAnimating = false;
      this.renderValue(end);
      return;
    }

    this.hasPlayed = true;
    this.isAnimating = true;
    this.renderValue(start);

    const delayMs = Math.max(0, this.delay() * 1000);
    const durationMs = Math.max(16, this.duration() * 1000);

    this.ngZone.runOutsideAngular(() => {
      const begin = () => {
        if (this.destroyed) return;
        const startTime = performance.now();

        const step = (now: number) => {
          if (this.destroyed) return;
          const rawT = Math.min(1, (now - startTime) / durationMs);
          const eased = this.applyEasing(rawT);
          const current = start + (end - start) * eased;
          this.renderValue(rawT >= 1 ? end : current);

          if (rawT < 1) {
            this.rafId = requestAnimationFrame(step);
          } else {
            this.rafId = null;
            this.isAnimating = false;
          }
        };

        this.rafId = requestAnimationFrame(step);
      };

      if (delayMs > 0) {
        this.delayTimer = setTimeout(begin, delayMs);
      } else {
        begin();
      }
    });
  }

  private setupViewObserver(): void {
    if (typeof IntersectionObserver === 'undefined') {
      this.play();
      return;
    }

    this.observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          this.observer?.disconnect();
          this.observer = undefined;
          if (!this.hasPlayed) {
            this.play();
          }
        }
      },
      { threshold: 0.1 },
    );

    this.observer.observe(this.hostRef.nativeElement);
  }

  private bounds(): { start: number; end: number } {
    const a = this.from();
    const b = this.to();
    if (this.direction() === 'down') {
      return a >= b ? { start: a, end: b } : { start: b, end: a };
    }
    return { start: a, end: b };
  }

  private applyEasing(t: number): number {
    switch (this.easing()) {
      case 'linear':
        return t;
      case 'easeInOut':
        return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      default:
        return 1 - Math.pow(1 - t, 3);
    }
  }

  private renderValue(value: number): void {
    const el = this.valueEl().nativeElement;
    const dec = Math.max(0, this.decimals());
    const rounded = dec === 0 ? Math.round(value) : Number(value.toFixed(dec));

    let formatted: string;
    if (this.format() === 'compact') {
      formatted = new Intl.NumberFormat('en', {
        notation: 'compact',
        maximumFractionDigits: Math.max(1, dec),
      }).format(rounded);
    } else {
      const fixed = dec > 0 ? rounded.toFixed(dec) : String(rounded);
      const [intPart, fracPart] = fixed.split('.');
      const sep = this.separator();
      const withSep = sep ? intPart.replace(/\B(?=(\d{3})+(?!\d))/g, sep) : intPart;
      formatted = fracPart !== undefined ? `${withSep}.${fracPart}` : withSep;
    }

    el.textContent = `${this.prefix()}${formatted}${this.suffix()}`;
  }

  private cancelTimers(): void {
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    if (this.delayTimer) {
      clearTimeout(this.delayTimer);
      this.delayTimer = undefined;
    }
    this.isAnimating = false;
  }
}
