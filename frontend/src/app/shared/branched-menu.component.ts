import { Component, computed, effect, input, output, signal } from '@angular/core';
import { ArrowRight01Icon } from '@hugeicons/core-free-icons';
import { HugeIconData, HugeiconComponent } from './hugeicon.component';

export interface BranchedMenuLeaf {
  value: string;
  label: string;
  icon?: HugeIconData;
  badge?: number;
  exact?: boolean;
}

export interface BranchedMenuGroup {
  label: string;
  icon?: HugeIconData;
  badge?: number;
  children: BranchedMenuLeaf[];
}

export type BranchedMenuItem = BranchedMenuGroup | BranchedMenuLeaf;

interface BranchElbow {
  key: string;
  d: string;
  length: number;
  delayMs: number;
  child: BranchedMenuLeaf;
}

interface BranchGeometry {
  totalHeight: number;
  trunkPath: string;
  trunkLength: number;
  elbows: BranchElbow[];
  activePath: string | null;
  activeLength: number;
}

export function isBranchedMenuGroup(item: BranchedMenuItem): item is BranchedMenuGroup {
  return 'children' in item && Array.isArray(item.children);
}

@Component({
  selector: 'app-branched-menu',
  standalone: true,
  imports: [HugeiconComponent],
  templateUrl: './branched-menu.component.html',
  styleUrl: './branched-menu.component.scss',
})
export class BranchedMenuComponent {
  readonly items = input.required<BranchedMenuItem[]>();
  readonly defaultOpen = input<number[]>([0]);
  readonly defaultActive = input<string | null>(null);
  readonly activeValue = input<string | null>(null);

  readonly color = input('#b7c4c9');
  readonly accentColor = input('#b4f52b');
  readonly lineColor = input('#3f3f46');
  readonly width = input<number | string>(240);
  readonly rowHeight = input(36);
  readonly indent = input(40);
  readonly trunk = input(14);
  readonly radius = input(10);
  readonly lineWidth = input(1.5);
  readonly fontSize = input(15);
  readonly drawDuration = input(400);
  readonly foldDuration = input(300);

  readonly selected = output<{ value: string; item: BranchedMenuLeaf }>();

  protected readonly chevronIcon = ArrowRight01Icon;
  protected readonly isGroup = isBranchedMenuGroup;

  private readonly openIndices = signal<Set<number>>(new Set([0]));
  private readonly internalActive = signal<string | null>(null);
  private initializedDefaults = false;

  protected readonly resolvedActive = computed(() => {
    const controlled = this.activeValue();
    return controlled !== null ? controlled : this.internalActive();
  });

  protected readonly resolvedWidth = computed(() => {
    const w = this.width();
    return typeof w === 'number' ? `${w}px` : w;
  });

  protected readonly geometries = computed<Map<number, BranchGeometry>>(() => {
    const map = new Map<number, BranchGeometry>();
    const items = this.items();
    const rowH = this.rowHeight();
    const trunkX = this.trunk();
    const indentX = this.indent();
    const r = Math.max(0, Math.min(this.radius(), rowH / 2, Math.max(0, indentX - trunkX - 8)));
    const endX = Math.max(trunkX + r + 4, indentX - 8);
    const drawMs = this.drawDuration();
    const activeVal = this.resolvedActive();

    items.forEach((item, index) => {
      if (!isBranchedMenuGroup(item) || item.children.length === 0) {
        return;
      }

      const count = item.children.length;
      const totalHeight = count * rowH;
      const lastY = (count - 0.5) * rowH;
      const trunkEnd = Math.max(0, lastY - r);
      const trunkPath = `M ${trunkX} 0 L ${trunkX} ${trunkEnd}`;
      const trunkLength = Math.max(1, trunkEnd);

      const elbows: BranchElbow[] = item.children.map((child, childIndex) => {
        const y = (childIndex + 0.5) * rowH;
        const elbowStartY = Math.max(0, y - r);
        const d = `M ${trunkX} ${elbowStartY} A ${r} ${r} 0 0 0 ${trunkX + r} ${y} L ${endX} ${y}`;
        const length = Math.max(1, (Math.PI * r) / 2 + Math.max(0, endX - (trunkX + r)));
        const delayMs =
          trunkEnd > 0 ? Math.round((elbowStartY / trunkEnd) * drawMs * 0.5) : 0;
        return {
          key: `${child.value}-${childIndex}`,
          d,
          length,
          delayMs,
          child,
        };
      });

      const activeIndex = item.children.findIndex((child) =>
        this.matchesValue(child, activeVal),
      );
      let activePath: string | null = null;
      let activeLength = 0;

      if (activeIndex >= 0) {
        const activeY = (activeIndex + 0.5) * rowH;
        const cornerY = Math.max(0, activeY - r);
        activePath = `M ${trunkX} 0 L ${trunkX} ${cornerY} A ${r} ${r} 0 0 0 ${trunkX + r} ${activeY} L ${endX} ${activeY}`;
        activeLength = Math.max(
          1,
          cornerY + (Math.PI * r) / 2 + Math.max(0, endX - (trunkX + r)),
        );
      }

      map.set(index, {
        totalHeight,
        trunkPath,
        trunkLength,
        elbows,
        activePath,
        activeLength,
      });
    });

    return map;
  });

  constructor() {
    effect(() => {
      const defaults = this.defaultOpen();
      const fallbackActive = this.defaultActive();
      if (!this.initializedDefaults) {
        this.initializedDefaults = true;
        this.openIndices.set(new Set(defaults));
        if (fallbackActive !== null) {
          this.internalActive.set(fallbackActive);
        }
      }
    });

    effect(() => {
      const activeVal = this.resolvedActive();
      const items = this.items();
      if (!activeVal) {
        return;
      }

      const activeGroupIdx = items.findIndex(
        (item) =>
          isBranchedMenuGroup(item) &&
          item.children.some((child) => this.matchesValue(child, activeVal)),
      );

      if (activeGroupIdx >= 0) {
        this.openIndices.update((current) => {
          if (current.has(activeGroupIdx)) {
            return current;
          }
          const next = new Set(current);
          next.add(activeGroupIdx);
          return next;
        });
      }
    });
  }

  protected isOpen(index: number): boolean {
    return this.openIndices().has(index);
  }

  protected toggleGroup(index: number): void {
    this.openIndices.update((current) => {
      const next = new Set(current);
      if (next.has(index)) {
        next.delete(index);
      } else {
        next.add(index);
      }
      return next;
    });
  }

  protected selectLeaf(leaf: BranchedMenuLeaf): void {
    this.internalActive.set(leaf.value);
    this.selected.emit({ value: leaf.value, item: leaf });
  }

  protected isLeafActive(leaf: BranchedMenuLeaf): boolean {
    return this.matchesValue(leaf, this.resolvedActive());
  }

  protected hasActiveChild(group: BranchedMenuGroup): boolean {
    const activeVal = this.resolvedActive();
    return group.children.some((child) => this.matchesValue(child, activeVal));
  }

  protected groupBadge(group: BranchedMenuGroup): number {
    if (group.badge && group.badge > 0) {
      return group.badge;
    }
    return group.children.reduce((sum, child) => sum + (child.badge ?? 0), 0);
  }

  protected geometryFor(index: number): BranchGeometry | undefined {
    return this.geometries().get(index);
  }

  private matchesValue(leaf: BranchedMenuLeaf, current: string | null): boolean {
    if (!current) {
      return false;
    }
    const cleanCurrent = current.split(/[?#]/)[0];
    if (leaf.exact) {
      return cleanCurrent === leaf.value;
    }
    return (
      cleanCurrent === leaf.value ||
      cleanCurrent.startsWith(`${leaf.value}/`)
    );
  }
}
