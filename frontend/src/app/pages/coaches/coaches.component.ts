import { HttpErrorResponse } from '@angular/common/http';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { of, throwError } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { errorMessage, UiService } from '../../core/ui.service';
import { Coach } from '../../models/models';
import { AvatarComponent } from '../../shared/avatar.component';
import { IconComponent } from '../../shared/icon.component';
import previewCoaches from './coaches.preview.json';

type DirectoryCoach = Pick<
  Coach,
  | 'id'
  | 'name'
  | 'email'
  | 'phone'
  | 'specialty'
  | 'bio'
  | 'is_active'
  | 'member_count'
  | 'avatar_seed'
  | 'avatar_style'
>;
type CoachDetails = Pick<DirectoryCoach, 'name' | 'phone' | 'specialty' | 'bio' | 'is_active'>;

@Component({
  selector: 'app-coaches',
  imports: [AvatarComponent, FormsModule, IconComponent],
  templateUrl: './coaches.component.html',
  styleUrls: ['./coaches.component.scss', './coaches-form.scss'],
})
export class CoachesComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly ui = inject(UiService);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);

  private readonly preview = this.route.snapshot.data['preview'] === true;
  private sampleDirectory: DirectoryCoach[] = previewCoaches;

  readonly coaches = signal<DirectoryCoach[]>([]);
  readonly loading = signal(true);
  readonly saving = signal(false);
  readonly showForm = signal(false);
  readonly loadError = signal('');
  readonly saveError = signal('');
  readonly notice = signal('');

  search = '';
  editingId: number | null = null;
  form = this.emptyForm();

  ngOnInit(): void {
    this.load();
  }

  get filtered(): DirectoryCoach[] {
    const query = this.search.trim().toLowerCase();
    return this.coaches().filter(
      ({ name, specialty }) =>
        name.toLowerCase().includes(query) || specialty.toLowerCase().includes(query),
    );
  }

  load(openRequestedForm = true): void {
    this.loading.set(true);
    this.loadError.set('');
    const directory = this.preview
      ? of(this.sampleDirectory)
      : this.api.all<DirectoryCoach>('/coaches');
    directory.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (coaches) => {
        this.coaches.set(coaches);
        this.loading.set(false);
        if (openRequestedForm && this.route.snapshot.queryParamMap.get('add') === 'true') {
          this.openAdd();
        }
      },
      error: (error: unknown) => {
        this.coaches.set([]);
        this.loadError.set(errorMessage(error));
        this.loading.set(false);
      },
    });
  }

  openAdd(): void {
    this.editingId = null;
    this.form = this.emptyForm();
    this.saveError.set('');
    this.showForm.set(true);
  }

  edit(coach: DirectoryCoach): void {
    if (this.preview) {
      this.openEdit(coach);
      return;
    }
    this.api.get<DirectoryCoach>('/coaches/' + coach.id)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({ next: (details) => this.openEdit(details), error: (err) => this.ui.error(err) });
  }

  private openEdit(coach: DirectoryCoach): void {
    this.editingId = coach.id;
    this.form = {
      name: coach.name,
      email: coach.email,
      password: '',
      phone: coach.phone,
      specialty: coach.specialty,
      bio: coach.bio,
      is_active: coach.is_active,
    };
    this.saveError.set('');
    this.showForm.set(true);
  }

  closeForm(): void {
    if (!this.saving()) {
      this.showForm.set(false);
    }
  }

  save(): void {
    if (this.saving()) {
      return;
    }

    this.saving.set(true);
    this.saveError.set('');
    this.notice.set('');
    const { email, password, is_active, ...details } = this.form;
    // The edit form can change status. Email and password belong to account creation.
    const request = this.preview
      ? this.savePreview(this.editingId, email, { ...details, is_active })
      : this.editingId !== null
        ? this.api.patch('/coaches/' + this.editingId, { ...details, is_active })
        : this.api.post('/coaches', { ...details, email, password });

    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: () => {
        this.saving.set(false);
        this.closeForm();
        this.notice.set('Coach details saved.');
        this.load(false);
      },
      error: (error: unknown) => {
        this.saving.set(false);
        const message = errorMessage(error);
        if (error instanceof HttpErrorResponse && (error.status === 401 || error.status === 403)) {
          this.closeForm();
          this.coaches.set([]);
          this.loadError.set(message);
          return;
        }
        this.saveError.set(message);
      },
    });
  }

  private savePreview(id: number | null, email: string, details: CoachDetails) {
    const coach = this.sampleDirectory.find((item) => item.id === id);
    if (coach?.is_active && !details.is_active && coach.member_count) {
      return throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { detail: 'Reassign active members before deactivating this coach.' },
          }),
      );
    }

    this.sampleDirectory = coach
      ? this.sampleDirectory.map((item) => (item.id === id ? { ...item, ...details } : item))
      : [
          ...this.sampleDirectory,
          {
            ...details,
            id: Math.max(0, ...this.sampleDirectory.map((item) => item.id)) + 1,
            email,
            member_count: 0,
            avatar_seed: '',
            avatar_style: 'notionists',
          },
        ];
    this.sampleDirectory.sort((first, second) => first.name.localeCompare(second.name));
    return of(undefined);
  }

  private emptyForm() {
    return {
      name: '',
      email: '',
      password: '',
      phone: '',
      specialty: 'Strength & conditioning',
      bio: '',
      is_active: true,
    };
  }
}
