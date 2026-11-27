import { Component } from '@angular/core';
import records from './progress.preview.json';

@Component({
  imports: [],
  selector: 'app-progress',
  styleUrl: './progress.component.scss',
  templateUrl: './progress.component.html',
})
export class ProgressComponent {
  // TODO: Load the history from /api/v1/progress/:memberId when this feature is enabled.
  protected readonly records = records;
}
