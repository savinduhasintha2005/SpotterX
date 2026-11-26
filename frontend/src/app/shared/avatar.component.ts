// frontend/src/app/shared/avatar.component.ts (Avatar with Fallback Initials)
import { Component, Input, OnChanges } from "@angular/core";
import { CommonModule } from "@angular/common";
import { AvatarService } from "../core/avatar.service";
import { initials } from "../core/ui.service";

@Component({
  selector: "app-avatar",
  standalone: true,
  imports: [CommonModule],
  template: `
    <span class="avatar" [class.small]="size === 'small'" [class.large]="size === 'large'">
      <img
        *ngIf="seed && !failed; else letters"
        [src]="avatars.url(seed, avatarStyle)"
        [alt]="name + ' avatar'"
        loading="lazy"
        referrerpolicy="no-referrer"
        (error)="failed = true"
      />
      <ng-template #letters>{{ initials(name) }}</ng-template>
    </span>
  `,
  styles: [
    ":host{display:inline-flex;flex-shrink:0}.avatar{overflow:hidden}.avatar img{width:100%;height:100%;object-fit:cover;display:block}",
  ],
})
export class AvatarComponent implements OnChanges {
  @Input() seed = "";
  @Input() name = "";
  @Input() avatarStyle = "notionists";
  @Input() size = "";
  failed = false;
  initials = initials;

  constructor(public avatars: AvatarService) {}

  ngOnChanges(): void {
    this.failed = false;
  }
}
