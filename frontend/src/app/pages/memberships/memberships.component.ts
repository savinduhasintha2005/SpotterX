import { DecimalPipe } from '@angular/common';
import { Component } from '@angular/core';
import plans from './memberships.preview.json';

@Component({
  imports: [DecimalPipe],
  selector: 'app-memberships',
  templateUrl: './memberships.component.html',
  styleUrl: './memberships.component.scss',
})
export class MembershipsComponent {
  // TODO: Connect the membership plan list and editing form to /api/v1/memberships.
  protected readonly plans = plans;
}
