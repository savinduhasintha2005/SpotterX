import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  BehaviorSubject,
  Observable,
  catchError,
  combineLatest,
  distinctUntilChanged,
  forkJoin,
  map,
  of,
  switchMap,
} from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { UiService, errorMessage, localDate } from '../../core/ui.service';
import { Member, MemberOption, ProgressEntry } from '../../models/models';
import {
  ActivityRibbonComponent,
  ActivityRibbonPoint,
} from '../../shared/activity-ribbon.component';

type MeasurementForm = Pick<ProgressEntry, 'recorded_on' | 'weight_kg' | 'height_cm' | 'notes'>;

@Component({
  imports: [ActivityRibbonComponent, FormsModule, RouterLink],
  selector: 'app-progress',
  styleUrl: './progress.component.scss',
  templateUrl: './progress.component.html',
})
export class ProgressComponent {
  private readonly api = inject(ApiService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly ui = inject(UiService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly auth = inject(AuthService);
  private readonly reload = new BehaviorSubject(0);
  protected readonly user = this.auth.user!;
  protected readonly members = signal<MemberOption[]>([]);
  protected readonly selected = signal(0);
  protected readonly records = signal<ProgressEntry[]>([]);
  protected readonly editable = this.user.role === 'owner' || this.user.role === 'member';
  protected readonly today = localDate();
  protected readonly busy = signal(false);
  protected readonly formError = signal('');
  protected draft: MeasurementForm | null = null;
  protected editingId: number | null = null;
  protected deleteId: number | null = null;
  private profile: Member | null = null;
  protected readonly points = computed<ActivityRibbonPoint[]>(() =>
    this.records().map((r) => ({ label: r.recorded_on, value: r.weight_kg })),
  );
  protected readonly bmiPoints = computed<ActivityRibbonPoint[]>(() =>
    this.records().map((r) => ({ label: r.recorded_on, value: r.bmi })),
  );
  protected readonly latest = computed(() => this.records().at(-1));
  protected readonly loading = signal(true);
  protected readonly error = signal('');

  constructor() {
    combineLatest([
      this.auth.userChanges.pipe(
        map((user) => user?.gym_id),
        distinctUntilChanged(),
      ),
      this.reload,
    ])
      .pipe(
        switchMap(() => {
          this.clear();
          this.members.set([]);
          const options =
            this.user.role === 'member' ? of([]) : this.api.all<MemberOption>('/members/options');
          return options.pipe(
            switchMap((members) => {
              this.members.set(members);
              return this.route.queryParamMap.pipe(
                switchMap((params) => this.history(members, params.get('member'))),
              );
            }),
            catchError((err) => this.failed(err)),
          );
        }),
        takeUntilDestroyed(),
      )
      .subscribe((rows) => {
        this.records.set(rows);
        this.loading.set(false);
      });
  }

  private clear() {
    this.error.set('');
    this.draft = null;
    this.deleteId = null;
    this.profile = null;
    this.records.set([]);
    this.selected.set(0);
    this.loading.set(true);
  }

  private failed(err: unknown) {
    this.error.set(errorMessage(err));
    return of([]);
  }

  private history(members: MemberOption[], requested: string | null) {
    this.clear();
    const own = this.user.role === 'member';
    const id = requested === null ? (own ? this.user.id : members[0]?.id) : Number(requested);
    if (!id || !(own ? id === this.user.id : members.some((member) => member.id === id))) {
      if (requested !== null) this.error.set('This member is unavailable in your workspace.');
      return of([]);
    }
    this.selected.set(id);
    return forkJoin({
      rows: this.api.get<ProgressEntry[]>('/progress/' + id),
      profile: this.api.get<Member>(own ? '/members/me' : '/members/' + id),
    }).pipe(
      map(({ rows, profile }) => {
        this.profile = profile;
        return rows;
      }),
      catchError((err) => this.failed(err)),
    );
  }

  protected select(id: string) {
    void this.router.navigate([], { relativeTo: this.route, queryParams: { member: id } });
  }
  protected edit(entry?: ProgressEntry): void {
    this.formError.set('');
    this.deleteId = null;
    this.editingId = entry?.id ?? null;
    this.draft = {
      recorded_on: entry?.recorded_on ?? this.today,
      height_cm: entry?.height_cm ?? this.profile?.height_cm ?? 170,
      weight_kg: entry?.weight_kg ?? this.profile?.weight_kg ?? 70,
      notes: entry?.notes ?? '',
    };
  }

  protected save(): void {
    if (this.busy() || !this.draft) return;
    const id = this.selected();
    const entryId = this.editingId;
    const path = this.user.role === 'owner' ? '/progress/' + id : '/progress';
    const request = entryId === null
      ? this.api.post<ProgressEntry>(path, this.draft)
      : this.api.patch<ProgressEntry>(path + '/' + entryId, this.draft);
    this.mutate(request, 'Measurement saved.');
  }

  protected confirmDelete(entryId: number): void {
    this.draft = null;
    this.formError.set('');
    this.deleteId = entryId;
  }

  protected remove(entryId: number): void {
    if (this.busy()) return;
    this.mutate(
      this.api.delete('/progress/' + this.selected() + '/' + entryId),
      'Measurement deleted.',
    );
  }

  private mutate(request: Observable<unknown>, message: string): void {
    this.busy.set(true);
    this.formError.set('');
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: () => {
        this.busy.set(false);
        this.ui.success(message);
        this.retry();
      },
      error: (err: unknown) => {
        this.busy.set(false);
        this.formError.set(errorMessage(err));
      },
    });
  }

  protected retry() {
    this.reload.next(this.reload.value + 1);
  }
}
