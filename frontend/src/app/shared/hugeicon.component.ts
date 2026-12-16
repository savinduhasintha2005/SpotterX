import { Component, ElementRef, Renderer2, effect, inject, input, viewChild } from '@angular/core';

export type HugeIconElement = readonly [string, Readonly<Record<string, string | number>>];

export type HugeIconData =
  | readonly HugeIconElement[]
  | [string, Record<string, string | number>][];

const SVG_NS = 'http://www.w3.org/2000/svg';

@Component({
  selector: 'app-hugeicon',
  standalone: true,
  template: `
    <svg
      #svgRoot
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      [attr.width]="size()"
      [attr.height]="size()"
    ></svg>
  `,
  styles: [
    `
      :host {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        line-height: 0;
      }

      svg {
        display: block;
        width: 100%;
        height: 100%;
      }
    `,
  ],
})
export class HugeiconComponent {
  readonly icon = input.required<HugeIconData>();
  readonly size = input<number>(18);
  readonly strokeWidth = input<number | null>(null);

  private readonly svgRoot = viewChild.required<ElementRef<SVGSVGElement>>('svgRoot');
  private readonly renderer = inject(Renderer2);

  constructor() {
    effect(() => {
      const svg = this.svgRoot().nativeElement;
      const elements = this.icon();
      const customStroke = this.strokeWidth();

      while (svg.firstChild) {
        svg.removeChild(svg.firstChild);
      }

      for (const [tag, attrs] of elements) {
        const node = this.renderer.createElement(tag, SVG_NS);
        for (const [rawKey, rawVal] of Object.entries(attrs)) {
          if (rawKey === 'key' || rawVal === undefined || rawVal === null) {
            continue;
          }
          const attrName = rawKey.replace(/[A-Z]/g, (match) => `-${match.toLowerCase()}`);
          const value =
            customStroke !== null && attrName === 'stroke-width'
              ? String(customStroke)
              : String(rawVal);
          this.renderer.setAttribute(node, attrName, value);
        }
        this.renderer.appendChild(svg, node);
      }
    });
  }
}
