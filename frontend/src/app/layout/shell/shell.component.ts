import { Component, signal } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { NavbarComponent } from '../navbar/navbar.component';
import { SidebarComponent } from '../sidebar/sidebar.component';

@Component({
  selector: 'app-shell',
  imports: [NavbarComponent, RouterOutlet, SidebarComponent],
  styleUrl: './shell.component.scss',
  templateUrl: './shell.component.html',
})
export class ShellComponent {
  protected readonly mobileOpen = signal(false);
  protected readonly ownerName = 'Preview Owner';
  protected readonly gymName = 'Preview Gym';
}
