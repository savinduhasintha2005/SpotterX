import { TitleCasePipe } from '@angular/common';
import { Component, input } from '@angular/core';
import { Branch } from '../../models/models';

@Component({
  selector: 'app-branch-summary',
  imports: [TitleCasePipe],
  templateUrl: './branch-summary.component.html',
  styleUrl: './branch-summary.component.scss',
})
export class BranchSummaryComponent {
  readonly branch = input.required<Branch>();
}
