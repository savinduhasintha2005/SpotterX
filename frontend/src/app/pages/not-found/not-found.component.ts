import { Component, inject } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';

@Component({
  selector: 'app-not-found',
  imports: [RouterLink],
  templateUrl: './not-found.component.html',
  styleUrl: './not-found.component.scss',
})
export class NotFoundComponent {
  private readonly routeData = inject(ActivatedRoute).snapshot.data;
  protected readonly offline = this.routeData['offline'] === true;
  protected readonly signIn = this.routeData['signIn'] ?? '/login';
}
