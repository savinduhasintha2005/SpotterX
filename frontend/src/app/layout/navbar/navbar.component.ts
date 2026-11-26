import { Component, input, output } from '@angular/core';
import { AvatarComponent } from '../../shared/avatar.component';
import { IconComponent } from '../../shared/icon.component';

@Component({
  selector: 'app-navbar',
  imports: [AvatarComponent, IconComponent],
  templateUrl: './navbar.component.html',
  styleUrl: './navbar.component.scss',
})
export class NavbarComponent {
  readonly ownerName = input.required<string>();
  readonly mobileOpen = input(false);
  readonly menuToggle = output<void>();
}
