import {
  Component,
  ElementRef,
  computed,
  effect,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';

export interface ActivityRibbonPoint {
  label: string;
  value: number;
}

interface ComputedPoint {
  x: number;
  y: number;
  label: string;
  value: number;
}

let nextRibbonId = 0;

@Component({
  selector: 'app-activity-ribbon',
  standalone: true,
  templateUrl: './activity-ribbon.component.html',
  styleUrl: './activity-ribbon.component.scss',
})
export class ActivityRibbonComponent {
  readonly label = input('Activity');
  readonly unit = input('');
  readonly data = input.required<ActivityRibbonPoint[]>();

  readonly color = input('#b4f52b');
  readonly width = input(388);
  readonly height = input(115);
  readonly strokeWidth = input(2.25);
  readonly rounded = input(true);
  readonly showGrid = input(true);
  readonly showDelta = input(true);
  readonly showRange = input(true);
  readonly decimals = input(1);

  readonly indexChange = output<{ index: number; point: ActivityRibbonPoint }>();

  private readonly svgEl = viewChild<ElementRef<SVGSVGElement>>('svgEl');

  protected readonly gradientId = `ribbon-grad-${++nextRibbonId}`;
  protected readonly hoverIndex = signal<number | null>(null);

  protected readonly activeIndex = computed(() => {
    const len = this.data().length;
    if (len === 0) return -1;
    const hovered = this.hoverIndex();
    if (hovered !== null && hovered >= 0 && hovered < len) {
      return hovered;
    }
    return len - 1;
  });

  protected readonly activePoint = computed<ActivityRibbonPoint | null>(() => {
    const idx = this.activeIndex();
    const list = this.data();
    return idx >= 0 && idx < list.length ? list[idx] : null;
  });

  protected readonly stats = computed(() => {
    const list = this.data();
    if (!list.length) {
      return { min: 0, max: 0, span: 1 };
    }
    let min = Number(list[0].value);
    let max = min;
    for (const item of list) {
      const v = Number(item.value);
      if (v < min) min = v;
      if (v > max) max = v;
    }
    const rawSpan = max - min;
    const pad = rawSpan > 0 ? rawSpan * 0.14 : Math.max(1, Math.abs(min) * 0.05);
    return {
      min,
      max,
      paddedMin: min - pad,
      paddedMax: max + pad,
      span: max - min + pad * 2,
    };
  });

  protected readonly delta = computed(() => {
    const list = this.data();
    const idx = this.activeIndex();
    if (list.length < 2 || idx < 0) {
      return null;
    }
    const baseline = Number(list[0].value);
    const current = Number(list[idx].value);
    const diff = current - baseline;
    const pct = baseline !== 0 ? (diff / Math.abs(baseline)) * 100 : 0;
    return {
      diff,
      pct,
      direction: diff > 0.0001 ? 'up' : diff < -0.0001 ? 'down' : 'flat',
    } as const;
  });

  protected readonly plottedPoints = computed<ComputedPoint[]>(() => {
    const list = this.data();
    if (!list.length) return [];

    const w = this.width();
    const h = this.height();
    const padX = 8;
    const padY = 12;
    const usableW = Math.max(1, w - padX * 2);
    const usableH = Math.max(1, h - padY * 2);
    const { paddedMin = 0, span = 1 } = this.stats();

    return list.map((pt, i) => {
      const x =
        list.length === 1
          ? w / 2
          : padX + (i / (list.length - 1)) * usableW;
      const normalized = (Number(pt.value) - paddedMin) / (span || 1);
      const y = padY + (1 - normalized) * usableH;
      return {
        x: Math.round(x * 100) / 100,
        y: Math.round(y * 100) / 100,
        label: pt.label,
        value: Number(pt.value),
      };
    });
  });

  protected readonly linePath = computed(() => {
    const pts = this.plottedPoints();
    if (!pts.length) return '';
    if (pts.length === 1) {
      const p = pts[0];
      return `M 8 ${p.y} L ${this.width() - 8} ${p.y}`;
    }
    if (!this.rounded() || pts.length === 2) {
      return pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');
    }
    return this.buildSmoothPath(pts);
  });

  protected readonly areaPath = computed(() => {
    const pts = this.plottedPoints();
    const line = this.linePath();
    if (!line || !pts.length) return '';
    const bottomY = this.height() - 4;
    if (pts.length === 1) {
      return `${line} L ${this.width() - 8} ${bottomY} L 8 ${bottomY} Z`;
    }
    const first = pts[0];
    const last = pts[pts.length - 1];
    return `${line} L ${last.x} ${bottomY} L ${first.x} ${bottomY} Z`;
  });

  protected readonly gridYs = computed(() => {
    const h = this.height();
    const padY = 12;
    const usableH = Math.max(1, h - padY * 2);
    return [0.2, 0.5, 0.8].map((t) => Math.round((padY + usableH * t) * 100) / 100);
  });

  protected readonly activePlot = computed<ComputedPoint | null>(() => {
    const pts = this.plottedPoints();
    const idx = this.activeIndex();
    return idx >= 0 && idx < pts.length ? pts[idx] : null;
  });

  constructor() {
    effect(() => {
      const idx = this.activeIndex();
      const pt = this.activePoint();
      if (idx >= 0 && pt && this.hoverIndex() !== null) {
        this.indexChange.emit({ index: idx, point: pt });
      }
    });
  }

  protected formatValue(val: number): string {
    const dec = this.decimals();
    return Number.isInteger(val) && dec === 0
      ? String(val)
      : Number(val.toFixed(dec)).toString();
  }

  protected formatDelta(diff: number): string {
    const sign = diff > 0 ? '+' : '';
    const unit = this.unit() ? ` ${this.unit()}` : '';
    return `${sign}${this.formatValue(diff)}${unit}`;
  }

  protected onPointerMove(event: PointerEvent): void {
    const svg = this.svgEl()?.nativeElement;
    const pts = this.plottedPoints();
    if (!svg || !pts.length) return;

    const rect = svg.getBoundingClientRect();
    if (rect.width <= 0) return;

    const relX = ((event.clientX - rect.left) / rect.width) * this.width();
    let nearestIdx = 0;
    let bestDist = Infinity;

    for (let i = 0; i < pts.length; i++) {
      const dist = Math.abs(pts[i].x - relX);
      if (dist < bestDist) {
        bestDist = dist;
        nearestIdx = i;
      }
    }

    if (this.hoverIndex() !== nearestIdx) {
      this.hoverIndex.set(nearestIdx);
    }
  }

  protected onPointerLeave(): void {
    this.hoverIndex.set(null);
  }

  protected onKeyDown(event: KeyboardEvent): void {
    const len = this.data().length;
    if (len < 2) return;

    const cur = this.activeIndex();
    if (event.key === 'ArrowLeft') {
      event.preventDefault();
      this.hoverIndex.set(Math.max(0, cur - 1));
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      this.hoverIndex.set(Math.min(len - 1, cur + 1));
    } else if (event.key === 'Escape') {
      this.hoverIndex.set(null);
    }
  }

  private buildSmoothPath(pts: ComputedPoint[]): string {
    const tension = 0.22;
    let d = `M ${pts[0].x} ${pts[0].y}`;
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[Math.max(0, i - 1)];
      const p1 = pts[i];
      const p2 = pts[i + 1];
      const p3 = pts[Math.min(pts.length - 1, i + 2)];

      const cp1x = p1.x + (p2.x - p0.x) * tension;
      const cp1y = p1.y + (p2.y - p0.y) * tension;
      const cp2x = p2.x - (p3.x - p1.x) * tension;
      const cp2y = p2.y - (p3.y - p1.y) * tension;

      d += ` C ${cp1x.toFixed(2)} ${cp1y.toFixed(2)}, ${cp2x.toFixed(2)} ${cp2y.toFixed(2)}, ${p2.x} ${p2.y}`;
    }
    return d;
  }
}
