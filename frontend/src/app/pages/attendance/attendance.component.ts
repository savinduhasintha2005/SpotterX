import { Component } from '@angular/core';
import records from './attendance.preview.json';

@Component({
  imports: [],
  selector: 'app-attendance',
  styleUrl: './attendance.component.scss',
  templateUrl: './attendance.component.html',
})
export class AttendanceComponent {
  // TODO: Load the history from /api/v1/attendance when this feature is enabled.
  protected readonly records = records;
}
