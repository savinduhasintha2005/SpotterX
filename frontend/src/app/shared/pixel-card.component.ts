import {
  AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  NgZone,
  computed,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';

interface PixelNode {
  x: number;
  y: number;
  color: string;
  distRatio: number;
  fadeAlpha: number;
  phase: number;
  speedMult: number;
  size: number;
  shimmerDir: number;
}

interface PulseWave {
  x: number;
  y: number;
  startTime: number;
  maxRadius: number;
}

@Component({
  selector: 'app-pixel-card',
  standalone: true,
  templateUrl: './pixel-card.component.html',
  styleUrl: './pixel-card.component.scss',
})
export class PixelCardComponent implements AfterViewInit {
  private readonly ngZone = inject(NgZone);
  private readonly destroyRef = inject(DestroyRef);

  readonly colors = input<string[]>(['#b4f52b', '#8cd8b6', '#4d7c2b']);
  readonly glowColor = input('#b4f52b');
  readonly shape = input<'square' | 'circle'>('square');
  readonly origin = input<'center' | 'top-left' | 'pointer'>('center');
  readonly gap = input(5);
  readonly pixelSize = input(2);
  readonly speed = input(35);
  readonly revealDuration = input(600);
  readonly spotlight = input(0.5);
  readonly glow = input(0.5);
  readonly opacity = input(0.35);
  readonly fade = input(0.7);
  readonly trigger = input<'hover' | 'always' | 'active'>('hover');
  readonly active = input(false);
  readonly radius = input(24);
  readonly clickPulse = input(true);
  readonly intro = input(true);
  readonly theme = input<'dark' | 'light'>('dark');

  private readonly cardEl = viewChild.required<ElementRef<HTMLElement>>('cardEl');
  private readonly canvasEl = viewChild.required<ElementRef<HTMLCanvasElement>>('canvasEl');

  protected readonly hovered = signal(false);

  protected readonly isHighlighted = computed(
    () => this.hovered() || this.active() || this.trigger() === 'always',
  );

  private pixels: PixelNode[] = [];
  private pulses: PulseWave[] = [];
  private rafId: number | null = null;
  private resizeObserver?: ResizeObserver;
  private introTimer?: ReturnType<typeof setTimeout>;
  private viewReady = false;
  private destroyed = false;

  private mode: 'idle' | 'appear' | 'disappear' = 'idle';
  private modeStart = 0;
  private lastPointerX = 0.5;
  private lastPointerY = 0.5;
  private width = 0;
  private height = 0;

  private readonly reducedMotion =
    typeof window !== 'undefined' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  constructor() {
    effect(() => {
      // Rebuild pixel grid if visual config inputs change after view init.
      this.colors();
      this.gap();
      this.origin();
      this.fade();
      if (this.viewReady && this.width > 0 && this.height > 0) {
        this.ngZone.runOutsideAngular(() => this.buildGrid());
      }
    });

    effect(() => {
      const trig = this.trigger();
      const act = this.active();
      if (!this.viewReady) return;
      if (trig === 'always' || (trig === 'active' && act)) {
        this.startMode('appear');
      } else if (trig === 'active' && !act && !this.hovered()) {
        this.startMode('disappear');
      }
    });

    this.destroyRef.onDestroy(() => {
      this.destroyed = true;
      if (this.rafId !== null) {
        cancelAnimationFrame(this.rafId);
      }
      if (this.introTimer) {
        clearTimeout(this.introTimer);
      }
      this.resizeObserver?.disconnect();
    });
  }

  ngAfterViewInit(): void {
    this.viewReady = true;
    this.ngZone.runOutsideAngular(() => {
      const host = this.cardEl().nativeElement;
      this.resizeObserver = new ResizeObserver(() => {
        this.resizeCanvas();
      });
      this.resizeObserver.observe(host);
      this.resizeCanvas();

      if (this.trigger() === 'always' || (this.trigger() === 'active' && this.active())) {
        this.startMode('appear');
      } else if (this.intro() && !this.reducedMotion) {
        this.startMode('appear');
        this.introTimer = setTimeout(() => {
          if (!this.destroyed && !this.hovered() && this.trigger() !== 'always') {
            this.startMode('disappear');
          }
        }, Math.max(450, this.revealDuration() + 180));
      }
    });
  }

  protected onPointerEnter(event: PointerEvent): void {
    this.hovered.set(true);
    this.updatePointer(event);
    if (this.introTimer) {
      clearTimeout(this.introTimer);
      this.introTimer = undefined;
    }
    this.ngZone.runOutsideAngular(() => {
      if (this.origin() === 'pointer') {
        this.recomputeDistances(this.lastPointerX * this.width, this.lastPointerY * this.height);
      }
      this.startMode('appear');
    });
  }

  protected onPointerMove(event: PointerEvent): void {
    this.updatePointer(event);
  }

  protected onPointerLeave(): void {
    this.hovered.set(false);
    const trig = this.trigger();
    if (trig === 'always' || (trig === 'active' && this.active())) {
      return;
    }
    this.ngZone.runOutsideAngular(() => this.startMode('disappear'));
  }

  protected onCardClick(event: MouseEvent): void {
    if (!this.clickPulse() || this.reducedMotion) {
      return;
    }
    const rect = this.cardEl().nativeElement.getBoundingClientRect();
    const x = rect.width > 0 ? event.clientX - rect.left : this.width / 2;
    const y = rect.height > 0 ? event.clientY - rect.top : this.height / 2;
    this.ngZone.runOutsideAngular(() => {
      this.pulses.push({
        x,
        y,
        startTime: performance.now(),
        maxRadius: Math.hypot(this.width, this.height) * 0.85,
      });
      if (this.mode === 'idle') {
        this.mode = 'appear';
        this.modeStart = performance.now();
        this.introTimer = setTimeout(() => {
          if (!this.destroyed && !this.hovered() && this.trigger() === 'hover') {
            this.startMode('disappear');
          }
        }, 420);
      }
      this.ensureLoop();
    });
  }

  private updatePointer(event: PointerEvent): void {
    const card = this.cardEl().nativeElement;
    const rect = card.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;

    const px = event.clientX - rect.left;
    const py = event.clientY - rect.top;
    this.lastPointerX = px / rect.width;
    this.lastPointerY = py / rect.height;
    card.style.setProperty('--pc-spot-x', `${px.toFixed(1)}px`);
    card.style.setProperty('--pc-spot-y', `${py.toFixed(1)}px`);
  }

  private resizeCanvas(): void {
    const card = this.cardEl().nativeElement;
    const canvas = this.canvasEl().nativeElement;
    const rect = card.getBoundingClientRect();
    const w = Math.max(1, Math.floor(rect.width));
    const h = Math.max(1, Math.floor(rect.height));

    if (w === this.width && h === this.height) {
      return;
    }

    this.width = w;
    this.height = h;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    const ctx = canvas.getContext('2d');
    ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
    card.style.setProperty('--pc-spot-x', `${(w * this.lastPointerX).toFixed(1)}px`);
    card.style.setProperty('--pc-spot-y', `${(h * this.lastPointerY).toFixed(1)}px`);

    this.buildGrid();
  }

  private buildGrid(): void {
    const step = Math.max(3, this.gap());
    const palette = this.colors().length ? this.colors() : ['#b4f52b'];
    const originCoords = this.resolveOrigin();
    const maxDist = Math.max(
      1,
      Math.hypot(
        Math.max(originCoords.x, this.width - originCoords.x),
        Math.max(originCoords.y, this.height - originCoords.y),
      ),
    );
    const fadeAmt = Math.min(1, Math.max(0, this.fade()));

    const nextPixels: PixelNode[] = [];
    for (let x = step / 2; x < this.width; x += step) {
      for (let y = step / 2; y < this.height; y += step) {
        const distRatio = Math.min(1, Math.hypot(x - originCoords.x, y - originCoords.y) / maxDist);
        const fadeAlpha = Math.max(0.15, 1 - distRatio * fadeAmt);
        nextPixels.push({
          x,
          y,
          color: palette[Math.floor(Math.random() * palette.length)],
          distRatio,
          fadeAlpha,
          phase: Math.random() * Math.PI * 2,
          speedMult: 0.6 + Math.random() * 0.8,
          size: this.mode === 'appear' ? this.pixelSize() : 0,
          shimmerDir: Math.random() > 0.5 ? 1 : -1,
        });
      }
    }
    this.pixels = nextPixels;
    if (this.mode !== 'idle') {
      this.ensureLoop();
    }
  }

  private recomputeDistances(ox: number, oy: number): void {
    const maxDist = Math.max(
      1,
      Math.hypot(Math.max(ox, this.width - ox), Math.max(oy, this.height - oy)),
    );
    const fadeAmt = Math.min(1, Math.max(0, this.fade()));
    for (const px of this.pixels) {
      px.distRatio = Math.min(1, Math.hypot(px.x - ox, px.y - oy) / maxDist);
      px.fadeAlpha = Math.max(0.15, 1 - px.distRatio * fadeAmt);
    }
  }

  private resolveOrigin(): { x: number; y: number } {
    switch (this.origin()) {
      case 'top-left':
        return { x: 0, y: 0 };
      case 'pointer':
        return { x: this.lastPointerX * this.width, y: this.lastPointerY * this.height };
      default:
        return { x: this.width / 2, y: this.height / 2 };
    }
  }

  private startMode(next: 'appear' | 'disappear'): void {
    if (this.reducedMotion) {
      this.mode = 'idle';
      return;
    }
    this.mode = next;
    this.modeStart = performance.now();
    this.ensureLoop();
  }

  private ensureLoop(): void {
    if (this.rafId !== null || this.destroyed) {
      return;
    }
    this.rafId = requestAnimationFrame(this.tick);
  }

  private readonly tick = (now: number): void => {
    this.rafId = null;
    if (this.destroyed) return;

    const canvas = this.canvasEl().nativeElement;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.clearRect(0, 0, this.width, this.height);

    const maxSize = Math.max(1, this.pixelSize());
    const minSize = maxSize * 0.35;
    const revealMs = Math.max(80, this.revealDuration());
    const elapsed = now - this.modeStart;
    const stepRate = Math.max(5, this.speed()) * 0.0022;
    const baseOpacity = Math.min(1, Math.max(0.05, this.opacity()));
    const isCircle = this.shape() === 'circle';

    this.pulses = this.pulses.filter((p) => now - p.startTime < 550);

    let anyAlive = this.mode === 'appear' || this.pulses.length > 0;

    for (const px of this.pixels) {
      let targetRatio = 0;

      if (this.mode === 'appear') {
        const delay = px.distRatio * revealMs * 0.72;
        if (elapsed > delay) {
          const progress = Math.min(1, (elapsed - delay) / (revealMs * 0.35));
          const wave = 0.5 + 0.5 * Math.sin(now * stepRate * px.speedMult + px.phase);
          targetRatio = progress * (0.45 + 0.55 * wave);
        }
      } else if (this.mode === 'disappear') {
        const delay = (1 - px.distRatio) * (revealMs * 0.35);
        const fadeOut = Math.max(0, 1 - Math.max(0, elapsed - delay) / (revealMs * 0.35));
        targetRatio = fadeOut * 0.6;
        if (fadeOut > 0.01) {
          anyAlive = true;
        }
      }

      let pulseBoost = 0;
      for (const pulse of this.pulses) {
        const pTime = (now - pulse.startTime) / 550;
        const ringRadius = pTime * pulse.maxRadius;
        const dist = Math.hypot(px.x - pulse.x, px.y - pulse.y);
        const band = Math.max(0, 1 - Math.abs(dist - ringRadius) / 48);
        pulseBoost = Math.max(pulseBoost, band * (1 - pTime));
      }

      const combinedRatio = Math.min(1.25, targetRatio + pulseBoost * 0.9);
      px.size = combinedRatio <= 0.01 ? 0 : minSize + (maxSize - minSize) * combinedRatio;

      if (px.size <= 0.05) continue;

      ctx.globalAlpha = Math.min(1, baseOpacity * px.fadeAlpha * (0.65 + pulseBoost * 0.6));
      ctx.fillStyle = px.color;

      if (isCircle) {
        ctx.beginPath();
        ctx.arc(px.x, px.y, px.size * 0.55, 0, Math.PI * 2);
        ctx.fill();
      } else {
        const half = px.size * 0.5;
        ctx.fillRect(px.x - half, px.y - half, px.size, px.size);
      }
    }

    ctx.globalAlpha = 1;

    if (!anyAlive && this.mode === 'disappear') {
      this.mode = 'idle';
      ctx.clearRect(0, 0, this.width, this.height);
      return;
    }

    if (anyAlive) {
      this.rafId = requestAnimationFrame(this.tick);
    }
  };
}
