import { Component, computed, input, signal } from '@angular/core';

@Component({
  selector: 'app-shiny-text',
  standalone: true,
  template: `
    <span
      class="shiny-text"
      [class.is-disabled]="disabled()"
      [class.is-loop]="!disabled() && trigger() === 'loop'"
      [class.is-once]="!disabled() && trigger() === 'once'"
      [class.is-hover-trigger]="!disabled() && trigger() === 'hover'"
      [class.is-hovered]="hovered()"
      [class.dir-right]="direction() === 'right'"
      [class.pause-on-hover]="pauseOnHover()"
      [class.follow-pointer]="followPointer()"
      [style.--st-color]="color()"
      [style.--st-shine]="shineColor()"
      [style.--st-speed]="speed() + 's'"
      [style.--st-delay]="delay() + 's'"
      [style.--st-timing]="timingFunction()"
      [style.--st-direction]="animationDirection()"
      [style.--st-glow]="glowStyle()"
      [style.backgroundImage]="gradientBackground()"
      [style.backgroundPosition]="pointerPos()"
      (pointerenter)="hovered.set(true)"
      (pointerleave)="hovered.set(false)"
      (pointermove)="onPointerMove($event)"
      >{{ text() }}<ng-content /></span
    >
  `,
  styleUrl: './shiny-text.component.scss',
})
export class ShinyTextComponent {
  readonly text = input('');
  readonly color = input('#b5b5b5');
  readonly shineColor = input('#ffffff');
  readonly speed = input(2);
  readonly shineWidth = input(40);
  readonly softness = input(0.8);
  readonly trigger = input<'loop' | 'hover' | 'once'>('loop');
  readonly delay = input(0);
  readonly angle = input(120);
  readonly bands = input(1);
  readonly glow = input(0);
  readonly direction = input<'left' | 'right'>('left');
  readonly easing = input<'smooth' | 'linear' | 'ease'>('smooth');
  readonly yoyo = input(false);
  readonly followPointer = input(false);
  readonly pauseOnHover = input(false);
  readonly disabled = input(false);

  protected readonly hovered = signal(false);
  protected readonly pointerPercent = signal(50);

  protected readonly timingFunction = computed(() => {
    switch (this.easing()) {
      case 'linear':
        return 'linear';
      case 'ease':
        return 'ease-in-out';
      default:
        return 'cubic-bezier(0.4, 0, 0.2, 1)';
    }
  });

  protected readonly animationDirection = computed(() => {
    const isRight = this.direction() === 'right';
    if (this.yoyo()) {
      return isRight ? 'alternate-reverse' : 'alternate';
    }
    return isRight ? 'reverse' : 'normal';
  });

  protected readonly glowStyle = computed(() => {
    const g = Math.max(0, Math.min(1, this.glow()));
    if (g <= 0 || this.disabled()) {
      return 'none';
    }
    const alpha = (g * 0.45).toFixed(2);
    return `0 0 ${Math.round(8 + g * 14)}px rgba(255, 255, 255, ${alpha})`;
  });

  protected readonly pointerPos = computed(() => {
    if (!this.followPointer()) {
      return null;
    }
    return `${this.pointerPercent()}% 50%`;
  });

  protected readonly gradientBackground = computed(() => {
    if (this.disabled()) {
      return 'none';
    }

    const base = this.color();
    const shine = this.shineColor();
    const deg = this.angle();
    const widthPct = Math.max(8, Math.min(90, this.shineWidth()));
    const soft = Math.max(0.05, Math.min(1, this.softness()));
    const bandCount = Math.max(1, Math.min(4, Math.round(this.bands())));

    // Background is 300% wide; the visible window spans 33.33% at each end.
    // Keeping all shine bands inside [35%, 65%] ensures seamless loops.
    const zoneStart = 35;
    const zoneEnd = 65;
    const zoneSpan = zoneEnd - zoneStart;
    const halfBand = (widthPct / 100) * (zoneSpan / (2 * bandCount));
    const coreHalf = halfBand * (1 - soft * 0.72);

    const stops: string[] = [`${base} 0%`];
    for (let i = 0; i < bandCount; i++) {
      const center = zoneStart + ((i + 0.5) / bandCount) * zoneSpan;
      const start = Math.max(zoneStart - 1, center - halfBand).toFixed(2);
      const innerStart = Math.max(zoneStart, center - coreHalf).toFixed(2);
      const innerEnd = Math.min(zoneEnd, center + coreHalf).toFixed(2);
      const end = Math.min(zoneEnd + 1, center + halfBand).toFixed(2);
      stops.push(
        `${base} ${start}%`,
        `${shine} ${innerStart}%`,
        `${shine} ${innerEnd}%`,
        `${base} ${end}%`,
      );
    }
    stops.push(`${base} 100%`);

    return `linear-gradient(${deg}deg, ${stops.join(', ')})`;
  });

  protected onPointerMove(event: PointerEvent): void {
    if (!this.followPointer()) {
      return;
    }
    const target = event.currentTarget as HTMLElement | null;
    if (!target) return;
    const rect = target.getBoundingClientRect();
    if (rect.width <= 0) return;
    const ratio = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
    this.pointerPercent.set(Math.round((1 - ratio) * 100));
  }
}
