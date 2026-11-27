import { Component, inject } from '@angular/core';
import { AuthService } from '../../core/auth.service';
import applications from './platform-admin.preview.json';

@Component({
  selector: 'app-platform-admin',
  templateUrl: './platform-admin.component.html',
  styleUrl: './platform-admin.component.scss',
})
export class PlatformAdminComponent {
  protected readonly auth = inject(AuthService);

  // TODO: Connect the application queue and review actions to the gym approval API.
  protected readonly applications = applications;
}
