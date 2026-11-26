import { Component, Input, OnChanges } from "@angular/core";
import { CommonModule } from "@angular/common";
import { AvatarService } from "../core/avatar.service";
import { initials } from "../core/ui.service";

@Component({
  selector: "app-avatar",
  standalone: true,
  imports: [CommonModule],
  templateUrl: "./avatar.component.html",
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
