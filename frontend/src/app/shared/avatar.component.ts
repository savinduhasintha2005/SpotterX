import { Component, Input, OnChanges, OnDestroy, SimpleChanges, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AvatarService } from '../core/avatar.service';
import { initials } from '../core/ui.service';

@Component({
  selector: 'app-avatar',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './avatar.component.html',
  styleUrl: './avatar.component.scss',
})
export class AvatarComponent implements OnChanges, OnDestroy {
  @Input() seed = '';
  @Input() name = '';
  @Input() avatarStyle = 'notionists';
  @Input() size = '';
  readonly failed = signal(false);
  private timer?: ReturnType<typeof setTimeout>;
  initials = initials;
  constructor(public avatars: AvatarService) {}
  ngOnChanges(changes: SimpleChanges): void {
    if (!changes['seed'] && !changes['avatarStyle']) return;
    this.finished();
    this.failed.set(false);
    if (this.seed) this.timer = setTimeout(() => this.failed.set(true), 5000);
  }
  finished(): void {
    clearTimeout(this.timer);
  }
  ngOnDestroy(): void {
    this.finished();
  }
}
