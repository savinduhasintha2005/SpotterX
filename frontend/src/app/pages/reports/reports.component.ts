import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { errorMessage } from '../../core/ui.service';

type ReportKind = 'payments' | 'members' | 'attendance';

interface ColumnDef {
  key: string;
  label: string;
}

const REPORT_COLUMNS: Record<ReportKind, ColumnDef[]> = {
  payments: [
    { key: 'receipt_number', label: 'Receipt' },
    { key: 'member_name', label: 'Member' },
    { key: 'amount', label: 'Amount (LKR)' },
    { key: 'paid_on', label: 'Payment Date' },
    { key: 'period_start', label: 'Coverage Start' },
    { key: 'period_end', label: 'Coverage End' },
    { key: 'method', label: 'Method' },
    { key: 'reference', label: 'Reference' },
  ],
  members: [
    { key: 'id', label: 'Member ID' },
    { key: 'name', label: 'Full Name' },
    { key: 'email', label: 'Email' },
    { key: 'is_active', label: 'Active' },
    { key: 'joined_on', label: 'Joined On' },
  ],
  attendance: [
    { key: 'id', label: 'Attendance ID' },
    { key: 'member_name', label: 'Member' },
    { key: 'visit_date', label: 'Date' },
    { key: 'checked_in_at', label: 'Checked In At' },
  ],
};

export function escapeCsvCell(value: unknown): string {
  if (value === null || value === undefined) return '';
  const raw = String(value);
  const text = typeof value === 'string' && /^[\s]*[=+@-]/.test(value) ? "'" + raw : raw;
  if (/[",\r\n]/.test(text)) {
    return `"${text.replace(/"/g, '""')}"`;
  }
  return text;
}

export function serializeCsv(rows: Record<string, unknown>[], columns: ColumnDef[]): string {
  const header = columns.map((c) => escapeCsvCell(c.label)).join(',');
  const lines = rows.map((row) => columns.map((c) => escapeCsvCell(row[c.key])).join(','));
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
    this.error.set(null);
    this.emptyMessage.set(null);
    this.exportedCount.set(null);

    if (this.fromDate && this.toDate && this.fromDate > this.toDate) {
      this.error.set('The end date must be on or after the start date.');
      return;
    }
    this.loading.set(true);
    const params = new URLSearchParams();
    if (this.fromDate) params.set('from_date', this.fromDate);
    if (this.toDate) params.set('to_date', this.toDate);
    const query = params.toString();
    const path = `/${this.reportKind}${query ? `?${query}` : ''}`;

    this.api.all<Record<string, unknown>>(path).subscribe({
      next: (rows) => {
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
        setTimeout(() => URL.revokeObjectURL(url), 0);

        this.exportedCount.set(rows.length);
        this.loading.set(false);
      },
      error: (err: unknown) => {
        this.error.set(errorMessage(err));
        this.loading.set(false);
      },
    });
  }
}
