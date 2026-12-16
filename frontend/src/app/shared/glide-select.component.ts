import {
  Component,
  ElementRef,
  HostListener,
  computed,
  effect,
  inject,
  input,
  model,
  output,
  signal,
  viewChild,
  viewChildren,
} from '@angular/core';
import { ArrowDown01Icon, CheckIcon } from '@hugeicons/core-free-icons';
import { HugeiconComponent } from './hugeicon.component';

export interface GlideSelectOption<T = string | number> {
  value: T;
  label: string;
  tag?: string;
  disabled?: boolean;
}

@Component({
  selector: 'app-glide-select',
  standalone: true,
  imports: [HugeiconComponent],
  templateUrl: './glide-select.component.html',
  styleUrl: './glide-select.component.scss',
})
export class GlideSelectComponent<T = string | number> {
  private readonly hostRef = inject(ElementRef<HTMLElement>);

  readonly options = input.required<GlideSelectOption<T>[]>();
  readonly value = model<T | null>(null);
  readonly defaultValue = input<T | null>(null);
  readonly placeholder = input('Select...');
  readonly ariaLabel = input('Select option');
  readonly showTags = input(false);

  readonly accentColor = input('#b4f52b');
  readonly surfaceColor = input('#1c1c1f');
  readonly highlightColor = input('#303033');
  readonly textColor = input('#f5f5f5');
  readonly size = input<'sm' | 'md' | 'lg'>('md');
  readonly radius = input(12);
  readonly menuWidth = input<number | string>(176);
  readonly placement = input<'bottom' | 'top'>('bottom');
  readonly align = input<'left' | 'right'>('left');
  readonly popDuration = input(180);
  readonly glideDuration = input(220);
  readonly rememberPosition = input(true);
  readonly disabled = input(false);

  readonly selectionChange = output<{ value: T; option: GlideSelectOption<T> }>();

  private readonly triggerBtn = viewChild<ElementRef<HTMLButtonElement>>('triggerBtn');
  private readonly optionBtns = viewChildren<ElementRef<HTMLButtonElement>>('optionBtn');

  protected readonly chevronIcon = ArrowDown01Icon;
  protected readonly checkIcon = CheckIcon;

  protected readonly isOpen = signal(false);
  protected readonly highlightedIndex = signal(-1);
  protected readonly pillTop = signal(0);
  protected readonly pillHeight = signal(34);
  protected readonly pillVisible = signal(false);
  protected readonly skipNextGlide = signal(false);

  private initializedDefault = false;

  protected readonly selectedIndex = computed(() => {
    const current = this.value();
    return this.options().findIndex((opt) => opt.value === current);
  });

  protected readonly selectedOption = computed<GlideSelectOption<T> | null>(() => {
    const idx = this.selectedIndex();
    return idx >= 0 ? this.options()[idx] : null;
  });

  protected readonly resolvedMenuMinWidth = computed(() => {
    const mw = this.menuWidth();
    if (typeof mw === 'number') {
      return `max(100%, ${mw}px)`;
    }
    return mw;
  });

  constructor() {
    effect(() => {
      const def = this.defaultValue();
      if (!this.initializedDefault) {
        this.initializedDefault = true;
        if (this.value() === null && def !== null) {
          this.value.set(def);
        }
      }
    });

    effect(() => {
      const open = this.isOpen();
      const idx = this.highlightedIndex();
      const btns = this.optionBtns();

      if (!open || idx < 0 || idx >= btns.length) {
        this.pillVisible.set(false);
        return;
      }

      const target = btns[idx]?.nativeElement;
      if (!target) {
        this.pillVisible.set(false);
        return;
      }

      this.pillTop.set(target.offsetTop);
      this.pillHeight.set(target.offsetHeight);
      this.pillVisible.set(true);
    });
  }

  @HostListener('document:pointerdown', ['$event'])
  onDocumentPointerDown(event: PointerEvent): void {
    if (!this.isOpen()) {
      return;
    }
    const target = event.target as Node | null;
    if (target && !this.hostRef.nativeElement.contains(target)) {
      this.close();
    }
  }

  @HostListener('keydown', ['$event'])
  onKeyDown(event: KeyboardEvent): void {
    if (this.disabled()) {
      return;
    }

    const opts = this.options();
    if (!opts.length) {
      return;
    }

    if (!this.isOpen()) {
      if (
        event.key === 'ArrowDown' ||
        event.key === 'ArrowUp' ||
        event.key === 'Enter' ||
        event.key === ' '
      ) {
        event.preventDefault();
        this.open();
      }
      return;
    }

    switch (event.key) {
      case 'Escape':
        event.preventDefault();
        this.close();
        this.triggerBtn()?.nativeElement.focus();
        break;
      case 'ArrowDown':
        event.preventDefault();
        this.moveHighlight(1);
        break;
      case 'ArrowUp':
        event.preventDefault();
        this.moveHighlight(-1);
        break;
      case 'Home':
        event.preventDefault();
        this.highlightFirstEnabled(0, 1);
        break;
      case 'End':
        event.preventDefault();
        this.highlightFirstEnabled(opts.length - 1, -1);
        break;
      case 'Enter':
      case ' ':
        event.preventDefault();
        {
          const idx = this.highlightedIndex();
          if (idx >= 0 && idx < opts.length && !opts[idx].disabled) {
            this.selectIndex(idx);
          }
        }
        break;
      case 'Tab':
        this.close();
        break;
    }
  }

  protected toggle(): void {
    if (this.disabled()) {
      return;
    }
    if (this.isOpen()) {
      this.close();
    } else {
      this.open();
    }
  }

  protected open(): void {
    if (this.disabled() || this.isOpen()) {
      return;
    }

    const opts = this.options();
    const selIdx = this.selectedIndex();
    const startIdx =
      this.rememberPosition() && selIdx >= 0
        ? selIdx
        : opts.findIndex((opt) => !opt.disabled);

    this.skipNextGlide.set(true);
    this.highlightedIndex.set(startIdx);
    this.isOpen.set(true);

    requestAnimationFrame(() => {
      this.skipNextGlide.set(false);
      if (startIdx >= 0) {
        this.optionBtns()[startIdx]?.nativeElement.scrollIntoView({ block: 'nearest' });
      }
    });
  }

  protected close(): void {
    this.isOpen.set(false);
    this.pillVisible.set(false);
  }

  protected onOptionEnter(index: number): void {
    const opt = this.options()[index];
    if (!opt || opt.disabled) {
      return;
    }
    this.highlightedIndex.set(index);
  }

  protected onListLeave(): void {
    if (this.rememberPosition() && this.selectedIndex() >= 0) {
      this.highlightedIndex.set(this.selectedIndex());
    } else {
      this.highlightedIndex.set(-1);
    }
  }

  protected selectIndex(index: number): void {
    const option = this.options()[index];
    if (!option || option.disabled) {
      return;
    }
    this.value.set(option.value);
    this.selectionChange.emit({ value: option.value, option });
    this.close();
    this.triggerBtn()?.nativeElement.focus();
  }

  private moveHighlight(step: 1 | -1): void {
    const opts = this.options();
    const len = opts.length;
    if (!len) {
      return;
    }

    let idx = this.highlightedIndex();
    if (idx < 0) {
      idx = step === 1 ? -1 : 0;
    }

    for (let tried = 0; tried < len; tried++) {
      idx = (idx + step + len) % len;
      if (!opts[idx].disabled) {
        this.highlightedIndex.set(idx);
        this.optionBtns()[idx]?.nativeElement.scrollIntoView({ block: 'nearest' });
        return;
      }
    }
  }

  private highlightFirstEnabled(start: number, step: 1 | -1): void {
    const opts = this.options();
    for (let i = start; i >= 0 && i < opts.length; i += step) {
      if (!opts[i].disabled) {
        this.highlightedIndex.set(i);
        this.optionBtns()[i]?.nativeElement.scrollIntoView({ block: 'nearest' });
        return;
      }
    }
  }
}
