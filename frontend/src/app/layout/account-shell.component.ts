// frontend/src/app/layout/account-shell.component.ts (Focused Account Shell)
import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink, RouterOutlet } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { IconComponent } from '../shared/icon.component';

@Component({
  selector: 'app-account-shell',
  standalone: true,
  imports: [CommonModule, RouterLink, RouterOutlet, IconComponent],
  templateUrl: './account-shell.component.html',
  styleUrl: './account-shell.component.scss',
})
export class AccountShellComponent {
  constructor(public auth: AuthService) {}
}
