import {
  ChangeDetectorRef,
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  ViewChild,
} from "@angular/core";
import { Subject, Subscription, debounceTime } from "rxjs";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { ActivatedRoute, RouterLink } from "@angular/router";
import { ApiService } from "../../core/api.service";
import { AuthService } from "../../core/auth.service";
import { UiService, localDate } from "../../core/ui.service";
import {
  Member,
  MemberOption,
  PageResult,
  Workout,
  ExercisePack,
} from "../../models/models";
import {
  emptyPackForm,
  packForm,
  workoutCategories,
} from "../../core/workout-forms";
import { IconComponent } from "../../shared/icon.component";
import { ExerciseEditorComponent } from "../../shared/exercise-editor.component";
import { ExercisePackPickerComponent } from "../../shared/exercise-pack-picker.component";
import { workoutTone } from "../../core/workout-presentation";

type BuilderMode = "edit" | "copy" | "revise";

@Component({
  selector: "app-workouts",
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    RouterLink,
    IconComponent,
    ExerciseEditorComponent,
    ExercisePackPickerComponent,
  ],
  templateUrl: "./workouts.component.html",
  styleUrl: "./workouts.component.scss",
})
export class WorkoutsComponent implements OnInit, OnDestroy {
  workouts: Workout[] = [];
  members: MemberOption[] = [];
  packs: ExercisePack[] = [];
  optionsLoading = true;
  packsLoading = false;
  packsFailed = false;
  builderLoading = false;
  profile: Member | null = null;
  profileLoading = false;
  memberFilter = 0;
  total = 0;
  offset = 0;
  readonly pageSize = 50;
  readonly categories = workoutCategories;
  private request?: Subscription;
  private optionsRequest?: Subscription;
  private packsRequest?: Subscription;
  private profileRequest?: Subscription;
  private detailRequest?: Subscription;
  private searchChanges = new Subject<void>();
  private searchSubscription?: Subscription;
  loading = true;
  saving = false;
  showBuilder = false;
  editingId: number | null = null;
  revisionId: number | null = null;
  selectedPackTitle = "";
  search = "";
  filter = "upcoming";
  today = localDate();
  workoutTone = workoutTone;
  weekStart = this.startOfWeek();
  weekWorkouts: Workout[] = [];
  weekLoading = false;
  private weekRequest?: Subscription;
  @ViewChild("packDialog") packDialog!: ElementRef<HTMLDialogElement>;
  form = this.emptyForm();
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
  selector: 'app-workouts',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, IconComponent, StatusBadgeComponent],
  templateUrl: './workouts.component.html',
  styleUrl: './workouts.component.scss',
})
export class WorkoutsComponent implements OnInit, OnDestroy {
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
    this.searchSubscription = this.searchChanges
      .pipe(debounceTime(250))
      .subscribe(() => {
        this.offset = 0;
        this.load();
      });
    if (this.auth.user?.role === "coach") {
      this.memberFilter =
        Number(this.route.snapshot.queryParamMap.get("member")) || 0;
      this.loadPacks();
      this.optionsRequest = this.api
        .all<MemberOption>("/members/options", 500)
        .subscribe({
          next: (items) => {
            this.members = items;
            this.optionsLoading = false;
            this.openRequestedBuilder();
            this.cdr.markForCheck();
          },
          error: (error) => {
            this.optionsLoading = false;
            this.ui.error(error);
            this.cdr.markForCheck();
          },
        });
    }
    this.load();
    if (this.auth.user?.role === "member") this.loadWeek();
  }

  private startOfWeek(): Date {
    const date = new Date(this.today + "T12:00:00");
    date.setDate(date.getDate() - ((date.getDay() + 6) % 7));
    return date;
  }

  get weekDays() {
    return Array.from({ length: 7 }, (_, index) => {
      const date = new Date(this.weekStart);
      date.setDate(date.getDate() + index);
      const key = localDate(date);
      return {
        date: key,
        workouts: this.weekWorkouts.filter(
          (workout) => workout.scheduled_date === key,
        ),
      };
    });
  }

  get nextWorkout(): Workout | undefined {
    return this.weekWorkouts.find(
      (workout) => !workout.completed && workout.scheduled_date >= this.today,
    );
  }

  get trainingDays(): number {
    return new Set(this.weekWorkouts.map((workout) => workout.scheduled_date))
      .size;
  }

  loadWeek(): void {
    this.weekRequest?.unsubscribe();
    this.weekLoading = true;
    const end = new Date(this.weekStart);
    end.setDate(end.getDate() + 6);
    this.weekRequest = this.api
      .all<Workout>(
        `/workouts?details=false&date_from=${localDate(this.weekStart)}&date_to=${localDate(end)}`,
        500,
      )
      .subscribe({
        next: (workouts) => {
          this.weekWorkouts = workouts.sort((a, b) =>
            a.scheduled_date.localeCompare(b.scheduled_date),
          );
          this.weekLoading = false;
          this.cdr.markForCheck();
        },
        error: (error) => {
          this.weekLoading = false;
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

  changeWeek(direction: number): void {
    const date = new Date(this.weekStart);
    date.setDate(date.getDate() + direction * 7);
    this.weekStart = date;
    this.loadWeek();
  }

  private openRequestedBuilder(): void {
    const params = this.route.snapshot.queryParamMap;
    const revision = Number(params.get("revise"));
    const edit = Number(params.get("edit"));
    if (revision || edit) {
      this.builderLoading = true;
      this.detailRequest = this.api
        .get<Workout>("/workouts/" + (revision || edit))
        .subscribe({
          next: (workout) => {
            this.builderLoading = false;
            this.openBuilder(workout, revision ? "revise" : "edit");
            this.cdr.markForCheck();
          },
          error: (error) => {
            this.builderLoading = false;
            this.ui.error(error);
            this.cdr.markForCheck();
          },
        });
    } else if (params.get("add") === "true") {
      const packId = params.get("pack");
      if (packId) {
        this.builderLoading = true;
        this.detailRequest = this.api
          .get<ExercisePack>("/exercise-packs/" + encodeURIComponent(packId))
          .subscribe({
            next: (pack) => {
              this.builderLoading = false;
              this.openBuilder();
              if (this.showBuilder) this.applyPack(pack);
              this.cdr.markForCheck();
            },
            error: (error) => {
              this.builderLoading = false;
              this.ui.error(error);
              this.cdr.markForCheck();
            },
          });
      } else this.openBuilder();
    }
  }

  emptyForm() {
    return { ...emptyPackForm(), member_id: 0, scheduled_date: localDate() };
  }

  loadPacks(): void {
    this.packsRequest?.unsubscribe();
    this.packsLoading = true;
    this.packsFailed = false;
    this.packsRequest = this.api
      .all<ExercisePack>("/exercise-packs", 500)
      .subscribe({
        next: (packs) => {
          this.packs = packs;
          this.packsLoading = false;
          this.cdr.markForCheck();
        },
        error: () => {
          this.packsLoading = false;
          this.packsFailed = true;
          this.cdr.markForCheck();
        },
      });
  }

  openPackPicker(): void {
    this.packDialog.nativeElement.showModal();
  }
  closePackPicker(): void {
    this.packDialog.nativeElement.close();
  }

  applyPack(pack: ExercisePack): void {
    this.form = { ...this.form, ...packForm(pack) };
    this.selectedPackTitle = pack.title;
    this.closePackPicker();
  }

  loadMemberContext(): void {
    this.profileRequest?.unsubscribe();
    this.profile = null;
    if (!this.form.member_id) {
      this.profileLoading = false;
      return;
    }
    this.profileLoading = true;
    this.profileRequest = this.api
      .get<Member>("/members/" + this.form.member_id)
      .subscribe({
        next: (profile) => {
          this.profile = profile;
          this.profileLoading = false;
          this.cdr.markForCheck();
        },
        error: (error) => {
          this.profileLoading = false;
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

  load(): void {
    this.request?.unsubscribe();
    this.loading = true;
    const member = this.memberFilter ? "&member_id=" + this.memberFilter : "";
    this.request = this.api
      .get<PageResult<Workout>>(
        `/workouts?details=false&limit=${this.pageSize}&offset=${this.offset}&status=${this.filter}&search=${encodeURIComponent(this.search)}${member}`,
      )
      .subscribe({
        next: (result) => {
          this.workouts = result.items;
          this.total = result.total;
          this.loading = false;
          this.cdr.markForCheck();
        },
        error: (error) => {
          this.loading = false;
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

  get filtered(): Workout[] {
    return this.workouts;
  }
  searchChanged(): void {
    this.searchChanges.next();
  }
  setFilter(filter: string): void {
    this.filter = filter;
    this.offset = 0;
    this.load();
  }
  changeMember(): void {
    this.offset = 0;
    this.load();
  }
  changePage(direction: number): void {
    this.offset = Math.max(0, this.offset + direction * this.pageSize);
    this.load();
  }

  openBuilder(workout?: Workout, mode: BuilderMode = "edit"): void {
    if (this.optionsLoading || this.builderLoading || this.saving) return;
    if (workout && mode === "edit" && workout.started) {
      this.ui.show(
        "This workout has started. Revise it to plan the next session.",
        "error",
      );
      return;
    }
    if (
      workout &&
      (workout.exercise_count ?? workout.exercises.length) >
        workout.exercises.length
    ) {
      this.builderLoading = true;
      this.detailRequest = this.api
        .get<Workout>("/workouts/" + workout.id)
        .subscribe({
          next: (detail) => {
            this.builderLoading = false;
            this.openBuilder(detail, mode);
            this.cdr.markForCheck();
          },
          error: (error) => {
            this.builderLoading = false;
            this.ui.error(error);
            this.cdr.markForCheck();
          },
        });
      return;
    }
    if (!this.members.length) {
      this.ui.show(
        "You need an assigned active member before creating a workout.",
        "error",
      );
      return;
    }
    this.editingId = workout && mode === "edit" ? workout.id : null;
    this.revisionId = workout && mode === "revise" ? workout.id : null;
    this.selectedPackTitle = "";
    this.form = this.emptyForm();
    this.form.member_id =
      this.members.find((member) => member.id === this.memberFilter)?.id ||
      this.members[0].id;
    if (workout) {
      const nextDay = new Date(Date.now() + 86_400_000);
      this.form = {
        ...packForm(workout),
        member_id: workout.member_id,
        scheduled_date:
          mode === "edit"
            ? workout.scheduled_date
            : mode === "revise" && workout.scheduled_date <= localDate()
              ? localDate(nextDay)
              : mode === "revise"
                ? workout.scheduled_date
                : localDate(),
      };
    }
    this.showBuilder = true;
    this.loadMemberContext();
  }

  save(): void {
    if (this.saving) return;
    this.saving = true;
    const request = this.revisionId
      ? this.api.post<Workout>(
          `/workouts/${this.revisionId}/revisions`,
          this.form,
        )
      : this.editingId
        ? this.api.patch<Workout>("/workouts/" + this.editingId, this.form)
        : this.api.post<Workout>("/workouts", this.form);
    request.subscribe({
      next: () => {
        this.saving = false;
        this.showBuilder = false;
        this.ui.success(
          this.revisionId
            ? "Revised workout assigned. Previous sessions and progress are preserved."
            : "Workout saved and assigned to your member.",
        );
        this.load();
        this.cdr.markForCheck();
      },
      error: (error) => {
        this.saving = false;
        this.ui.error(error);
        this.cdr.markForCheck();
      },
    });
  }

  ngOnDestroy(): void {
    this.weekRequest?.unsubscribe();
    this.request?.unsubscribe();
    this.optionsRequest?.unsubscribe();
    this.packsRequest?.unsubscribe();
    this.profileRequest?.unsubscribe();
    this.detailRequest?.unsubscribe();
    this.searchSubscription?.unsubscribe();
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
