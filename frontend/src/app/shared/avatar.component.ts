import { Component, Input, OnChanges } from "@angular/core";
import { CommonModule } from "@angular/common";
import { AvatarService } from "../core/avatar.service";
import { initials } from "../core/ui.service";

@Component({
  selector: "app-avatar",
  standalone: true,
  imports: [CommonModule],
  templateUrl: "./avatar.component.html",
  styleUrl: "./avatar.component.scss",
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
