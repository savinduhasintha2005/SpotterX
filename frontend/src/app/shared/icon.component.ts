// frontend/src/app/shared/icon.component.ts (Reusable SVG Sprite Component)
import { Component, Input } from "@angular/core";

@Component({
  selector: "app-icon",
  standalone: true,
  template:
    '<svg aria-hidden="true" viewBox="0 0 24 24"><use [attr.href]="iconPath"></use></svg>',
  styles: [
    ":host { display:inline-flex; width:22px; height:22px; flex-shrink:0; vertical-align:middle; } svg { width:100%; height:100%; fill:none; stroke:currentColor; stroke-width:1.7; stroke-linecap:round; stroke-linejoin:round; }",
  ],
})
export class IconComponent {
  @Input() name = "activity";

  get iconPath(): string {
    return "assets/icons/icons.svg#" + this.name;
  }
}
