import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, OnDestroy, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Subject, Subscription, combineLatest, debounceTime } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { UiService, errorMessage, localDate } from '../../core/ui.service';
import { CompletedSet, Exercise, PageResult, Workout } from '../../models/models';
import { IconComponent } from '../../shared/icon.component';
import { StatusBadgeComponent } from '../../shared/status-badge.component';

type WorkoutFilter = 'all' | 'upcoming' | 'completed';

export interface SetDraft {
  reps: number | null;
  weight: number | null;
  saving: boolean;
  saved: boolean;
  error: string;
}

@Component({
  selector: 'app-workout-session',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, IconComponent, StatusBadgeComponent],
  templateUrl: './workout-session.component.html',
  styleUrl: './workouts.component.scss',
})
export class WorkoutSessionComponent implements OnInit, OnDestroy {
  workouts: Workout[] = [];
  selected: Workout | null = null;
  filter: WorkoutFilter = 'all';
  search = '';
  loading = true;
  detailLoading = false;
  completing = false;
  accessError = '';
  statusAnnouncement = '';
  today = localDate();

  private drafts = new Map<string, SetDraft>();
  private searchChanges = new Subject<void>();
  private subscriptions = new Subscription();
  private listRequest?: Subscription;
  private detailRequest?: Subscription;

  constructor(
    private api: ApiService,
    public auth: AuthService,
    private ui: UiService,
    private route: ActivatedRoute,
    private router: Router,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    this.subscriptions.add(
      this.searchChanges.pipe(debounceTime(250)).subscribe(() => this.loadList()),
    );

    this.subscriptions.add(
      combineLatest([this.route.paramMap, this.route.queryParamMap]).subscribe(
        ([params, queryParams]) => {
          const requestedId =
            Number(params.get('id')) || Number(queryParams.get('workout')) || 0;
          this.loadList(requestedId);
        },
      ),
    );
  }

  get isMember(): boolean {
    return this.auth.user?.role === 'member';
  }

  get canLogSelected(): boolean {
    if (!this.selected || !this.isMember) return false;
    return !this.selected.completed && this.selected.scheduled_date === this.today;
  }

  get isFutureSelected(): boolean {
    return Boolean(this.selected && this.selected.scheduled_date > this.today);
  }

  get isPastUnfinished(): boolean {
    return Boolean(
      this.selected &&
        !this.selected.completed &&
        this.selected.scheduled_date < this.today,
    );
  }

  get requiredSets(): number {
    if (!this.selected) return 0;
    if (this.selected.total_sets > 0) return this.selected.total_sets;
    return this.selected.exercises.reduce((sum, ex) => sum + (ex.sets || 0), 0);
  }

  get savedSetsCount(): number {
    return this.selected?.completed_sets.length ?? 0;
  }

  get completionPercent(): number {
    if (!this.requiredSets) return 0;
    return Math.min(100, Math.round((this.savedSetsCount / this.requiredSets) * 100));
  }

  get canComplete(): boolean {
    return (
      this.canLogSelected &&
      this.requiredSets > 0 &&
      this.savedSetsCount >= this.requiredSets &&
      !this.completing
    );
  }

  get selectedStatusBadge(): string {
    if (!this.selected) return '';
    if (this.selected.completed) return 'approved';
    if (this.selected.started) return 'pending';
    return 'upcoming';
  }

  setFilter(filter: WorkoutFilter): void {
    this.filter = filter;
    this.loadList();
  }

  onSearchChange(): void {
    this.searchChanges.next();
  }

  loadList(requestedId = 0): void {
    this.listRequest?.unsubscribe();
    this.loading = true;
    this.accessError = '';
    this.cdr.markForCheck();

    const params = [`limit=100`, `offset=0`, `status=${this.filter}`];
    if (this.search.trim()) {
      params.push(`search=${encodeURIComponent(this.search.trim())}`);
    }

    this.listRequest = this.api
      .get<PageResult<Workout>>(`/workouts?${params.join('&')}`)
      .subscribe({
        next: (result) => {
          this.workouts = result.items;
          this.loading = false;

          const targetId =
            requestedId ||
            Number(this.route.snapshot.paramMap.get('id')) ||
            Number(this.route.snapshot.queryParamMap.get('workout')) ||
            this.selected?.id ||
            0;

          if (targetId) {
            const match = this.workouts.find((item) => item.id === targetId);
            if (match) {
              this.applySelected(match);
            } else {
              this.loadWorkoutDetail(targetId);
            }
          } else if (this.workouts.length) {
            this.applySelected(this.workouts[0]);
          } else {
            this.selected = null;
            this.drafts.clear();
          }
          this.cdr.markForCheck();
        },
        error: (error) => {
          this.loading = false;
          this.ui.error(error);
          this.cdr.markForCheck();
        },
      });
  }

  selectWorkout(workout: Workout): void {
    this.accessError = '';
    this.applySelected(workout);
    if (this.route.snapshot.paramMap.get('id')) {
      this.router.navigate(['/workouts', workout.id], { replaceUrl: true });
    }
  }

  loadWorkoutDetail(workoutId: number): void {
    this.detailRequest?.unsubscribe();
    this.detailLoading = true;
    this.accessError = '';
    this.cdr.markForCheck();

    this.detailRequest = this.api.get<Workout>(`/workouts/${workoutId}`).subscribe({
      next: (workout) => {
        this.detailLoading = false;
        this.applySelected(workout);
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.detailLoading = false;
        this.selected = null;
        this.drafts.clear();
        this.accessError = errorMessage(error);
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }

  private applySelected(workout: Workout): void {
    this.selected = workout;
    this.syncDraftsFromWorkout(workout);
  }

  private syncDraftsFromWorkout(workout: Workout, preserveErrored = false): void {
    const savedMap = new Map<string, CompletedSet>();
    for (const entry of workout.completed_sets || []) {
      savedMap.set(this.setKey(entry.exercise_id, entry.set_number), entry);
    }

    const nextDrafts = new Map<string, SetDraft>();
    for (const exercise of workout.exercises || []) {
      const exId = exercise.id ?? 0;
      const defaultReps = this.parseTargetReps(exercise.reps);
      for (let setNum = 1; setNum <= exercise.sets; setNum++) {
        const key = this.setKey(exId, setNum);
        const saved = savedMap.get(key);
        const existing = this.drafts.get(key);
        if (preserveErrored && existing?.error) {
          nextDrafts.set(key, existing);
          continue;
        }
        nextDrafts.set(key, {
          reps: saved ? saved.actual_reps : defaultReps,
          weight: saved ? saved.weight_kg : 0,
          saving: false,
          saved: Boolean(saved),
          error: '',
        });
      }
    }
    this.drafts = nextDrafts;
  }

  private parseTargetReps(repsLabel: string): number | null {
    const match = /\d+/.exec(repsLabel || '');
    return match ? Number(match[0]) : 10;
  }

  setNumbers(count: number): number[] {
    return Array.from({ length: count }, (_, idx) => idx + 1);
  }

  setKey(exerciseId: number | undefined, setNumber: number): string {
    return `${exerciseId ?? 0}:${setNumber}`;
  }

  draftFor(exerciseId: number | undefined, setNumber: number): SetDraft {
    const key = this.setKey(exerciseId, setNumber);
    let draft = this.drafts.get(key);
    if (!draft) {
      draft = { reps: 10, weight: 0, saving: false, saved: false, error: '' };
      this.drafts.set(key, draft);
    }
    return draft;
  }

  savedCountForExercise(exercise: Exercise): number {
    if (!this.selected || !exercise.id) return 0;
    return this.selected.completed_sets.filter(
      (entry) => entry.exercise_id === exercise.id,
    ).length;
  }

  clearSetError(exerciseId: number | undefined, setNumber: number): void {
    const draft = this.draftFor(exerciseId, setNumber);
    if (draft.error) {
      draft.error = '';
    }
  }

  saveSet(exercise: Exercise, setNumber: number): void {
    if (!this.selected || !exercise.id) return;
    const draft = this.draftFor(exercise.id, setNumber);
    if (draft.saving) return;

    const reps = Number(draft.reps);
    const weight = draft.weight === null ? 0 : Number(draft.weight);
    if (!Number.isInteger(reps) || reps < 1 || reps > 200) {
      draft.error = 'Enter completed reps between 1 and 200.';
      this.statusAnnouncement = draft.error;
      return;
    }
    if (Number.isNaN(weight) || weight < 0 || weight > 600) {
      draft.error = 'Enter weight between 0 and 600 kg.';
      this.statusAnnouncement = draft.error;
      return;
    }

    draft.saving = true;
    draft.error = '';
    this.cdr.markForCheck();

    this.api
      .put<Workout>(`/workout-tracking/${this.selected.id}/sets`, {
        exercise_id: exercise.id,
        set_number: setNumber,
        actual_reps: reps,
        weight_kg: weight,
      })
      .subscribe({
        next: (updated) => {
          draft.saving = false;
          draft.saved = true;
          draft.error = '';
          this.replaceWorkoutInList(updated);
          this.selected = updated;
          this.syncDraftsFromWorkout(updated, true);
          this.statusAnnouncement = `${exercise.name} set ${setNumber} saved.`;
          this.ui.success(`Saved ${exercise.name} — Set ${setNumber}.`);
          this.cdr.markForCheck();
        },
        error: (error) => {
          // Retain the user's typed reps and weight so they can retry without re-entering.
          draft.saving = false;
          const message = errorMessage(error);
          draft.error = message;
          this.statusAnnouncement = `Could not save ${exercise.name} set ${setNumber}: ${message}`;
          this.ui.error(error);
          this.cdr.markForCheck();
        },
      });
  }

  completeWorkout(): void {
    if (!this.selected || !this.canComplete) return;
    this.completing = true;
    this.cdr.markForCheck();

    this.api
      .post<Workout>(`/workout-tracking/${this.selected.id}/complete`, {})
      .subscribe({
        next: (updated) => {
          this.completing = false;
          this.replaceWorkoutInList(updated);
          this.applySelected(updated);
          this.statusAnnouncement = `${updated.title} marked complete.`;
          this.ui.success('Workout completed and saved to your history.');
          this.cdr.markForCheck();
        },
        error: (error) => {
          this.completing = false;
          this.ui.error(error);
          this.cdr.markForCheck();
        },
      });
  }

  private replaceWorkoutInList(updated: Workout): void {
    const index = this.workouts.findIndex((item) => item.id === updated.id);
    if (index !== -1) {
      this.workouts = [
        ...this.workouts.slice(0, index),
        updated,
        ...this.workouts.slice(index + 1),
      ];
    }
  }

  ngOnDestroy(): void {
    this.listRequest?.unsubscribe();
    this.detailRequest?.unsubscribe();
    this.subscriptions.unsubscribe();
  }
}
