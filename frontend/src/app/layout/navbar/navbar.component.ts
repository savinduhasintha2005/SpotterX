import { TitleCasePipe } from '@angular/common';
import { Component, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { User } from '../../models/models';
import { AvatarComponent } from '../../shared/avatar.component';
import { IconComponent } from '../../shared/icon.component';

@Component({
  selector: 'app-navbar',
  imports: [AvatarComponent, IconComponent, RouterLink, TitleCasePipe],
  templateUrl: './navbar.component.html',
  styleUrl: './navbar.component.scss',
})
export class NavbarComponent {
  readonly user = input.required<User | null | undefined>();
  readonly unread = input(0);
  readonly mobileOpen = input(false);
  readonly menuToggle = output<void>();
}
