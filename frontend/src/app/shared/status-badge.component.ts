// frontend/src/app/shared/status-badge.component.ts (Reusable Status Pill)
import { Component, Input } from "@angular/core";

@Component({
  selector: "app-status",
  standalone: true,
  template: `
    <span
      class="badge"
      [class.green]="good"
      [class.amber]="pending"
      [class.red]="bad"
      [class.blue]="status === 'ready_for_payment'"
      [class.gray]="!good && !pending && !bad && status !== 'ready_for_payment'"
    >{{ label }}</span>
  `,
})
export class StatusBadgeComponent {
  @Input() status = "";

  get good(): boolean {
    return ["active", "approved", "verified"].includes(this.status);
  }

  get pending(): boolean {
    return [
      "pending",
      "pending_review",
      "proof_submitted",
      "payment_submitted",
      "awaiting_payment",
      "changes_requested",
    ].includes(this.status);
  }

  get bad(): boolean {
    return ["rejected", "suspended", "past_due"].includes(this.status);
  }

  get label(): string {
    return this.status
      .replace(/_/g, " ")
      .replace(/^./, (value) => value.toUpperCase());
  }
}
