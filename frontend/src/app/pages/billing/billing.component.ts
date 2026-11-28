import { DecimalPipe } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import plans from '../memberships/memberships.preview.json';

@Component({
  selector: 'app-billing',
  standalone: true,
  imports: [DecimalPipe],
  templateUrl: './billing.component.html',
  styleUrl: './billing.component.scss',
})
export class BillingComponent implements OnInit {
  isPaymentsPage = false;
  protected readonly plans = plans;

  constructor(private route: ActivatedRoute) {}

  ngOnInit(): void {
    this.isPaymentsPage = this.route.snapshot.data['payments'] === true;
  }
}
