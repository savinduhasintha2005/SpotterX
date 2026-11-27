import { DatePipe } from '@angular/common';
import { Component } from '@angular/core';
import notifications from './notifications.preview.json';

@Component({
  imports: [DatePipe],
  selector: 'app-notifications',
  templateUrl: './notifications.component.html',
  styleUrl: './notifications.component.scss',
})
export class NotificationsComponent {
  // TODO: Load the user's inbox from /api/v1/notifications when that feature is enabled.
  protected readonly notifications = notifications;
}
