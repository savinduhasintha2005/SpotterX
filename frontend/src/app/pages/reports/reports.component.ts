import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';

type ReportKind = 'payments' | 'members' | 'attendance';

interface ColumnDef {
  key: string;
  label: string;
}

const REPORT_COLUMNS: Record<ReportKind, ColumnDef[]> = {
  payments: [
    { key: 'id', label: 'Payment ID' },
    { key: 'member_name', label: 'Member' },
    { key: 'plan_name', label: 'Plan' },
    { key: 'amount_lkr', label: 'Amount (LKR)' },
    { key: 'payment_date', label: 'Payment Date' },
    { key: 'status', label: 'Status' },
  ],
  members: [
    { key: 'id', label: 'Member ID' },
    { key: 'full_name', label: 'Full Name' },
    { key: 'email', label: 'Email' },
    { key: 'status', label: 'Status' },
    { key: 'joined_at', label: 'Joined At' },
  ],
  attendance: [
    { key: 'id', label: 'Attendance ID' },
    { key: 'member_name', label: 'Member' },
    { key: 'check_in_date', label: 'Date' },
    { key: 'checked_in_at', label: 'Checked In At' },
  ],
};

export function escapeCsvCell(value: unknown): string {
  if (value === null || value === undefined) return '';
  const text = String(value);
  if (/[",\r\n]/.test(text)) {
    return `"${text.replace(/"/g, '""')}"`;
  }
  return text;
}

export function serializeCsv(rows: Record<string, unknown>[], columns: ColumnDef[]): string {
  const header = columns.map((c) => escapeCsvCell(c.label)).join(',');
  const lines = rows.map((row) =>
    columns.map((c) => escapeCsvCell(row[c.key])).join(','),
  );
  return [header, ...lines].join('\r\n');
}

@Component({
  imports: [FormsModule],
  selector: 'app-reports',
  styleUrl: './reports.component.scss',
  templateUrl: './reports.component.html',
})
export class ReportsComponent {
  private readonly api = inject(ApiService);

  protected reportKind: ReportKind = 'payments';
  protected fromDate = '';
  protected toDate = '';

  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly emptyMessage = signal<string | null>(null);
  protected readonly exportedCount = signal<number | null>(null);

  protected exportCsv(): void {
    if (this.loading()) return;
    this.loading.set(true);
    this.error.set(null);
    this.emptyMessage.set(null);
    this.exportedCount.set(null);

    const params = new URLSearchParams();
    if (this.fromDate) params.set('from_date', this.fromDate);
    if (this.toDate) params.set('to_date', this.toDate);
    const query = params.toString();
    const path = `/${this.reportKind}${query ? `?${query}` : ''}`;

    this.api
      .get<Record<string, unknown>[] | { items: Record<string, unknown>[]; total: number }>(
        `${path}${query ? '&' : '?'}limit=100&offset=0`,
      )
      .subscribe({
        next: (res) => {
          const rows = Array.isArray(res) ? res : (res?.items ?? []);
          if (!rows.length) {
            this.emptyMessage.set('No records found for the selected branch and filters.');
            this.loading.set(false);
            return;
          }

          const csv = serializeCsv(rows, REPORT_COLUMNS[this.reportKind]);
          const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
          const url = URL.createObjectURL(blob);
          const link = document.createElement('a');
          link.href = url;
          link.download = `spotterx-${this.reportKind}-report.csv`;
          link.click();
          URL.revokeObjectURL(url);

          this.exportedCount.set(rows.length);
          this.loading.set(false);
        },
        error: () => {
          this.error.set('Could not export report. Please check your connection and try again.');
          this.loading.set(false);
        },
      });
  }
}
