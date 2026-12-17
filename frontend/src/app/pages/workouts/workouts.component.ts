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
import { ActivatedRoute, Router, RouterLink } from "@angular/router";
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
  private copyId: number | null = null;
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

  constructor(
    private api: ApiService,
    public auth: AuthService,
    private ui: UiService,
    private route: ActivatedRoute,
    private router: Router,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    const workoutId = Number(this.route.snapshot.queryParamMap.get("workout"));
    if (Number.isSafeInteger(workoutId) && workoutId > 0) {
      void this.router.navigate(["/workouts", workoutId], { replaceUrl: true });
      return;
    }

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
    this.copyId = workout && mode === "copy" ? workout.id : null;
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
    const { member_id, scheduled_date, ...draft } = this.form;
    const request = this.revisionId
      ? this.api.post<Workout>(
          `/workouts/${this.revisionId}/revisions`,
          this.form,
        )
      : this.editingId
        ? this.api.patch<Workout>("/workouts/" + this.editingId, this.form)
        : this.copyId
          ? this.api.post<Workout>(`/workouts/${this.copyId}/copy`, { member_id, scheduled_date, draft })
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

  get builderValidationHint(): string {
    if (!this.form.member_id) return "Select a member to assign this workout.";
    if (!this.form.title?.trim() || this.form.title.trim().length < 2) {
      return "Enter a workout title (at least 2 characters).";
    }
    if (!this.form.scheduled_date) return "Select a workout date.";
    if (
      !this.form.duration_minutes ||
      this.form.duration_minutes < 5 ||
      this.form.duration_minutes > 240
    ) {
      return "Enter a duration between 5 and 240 minutes.";
    }
    if (!this.form.exercises.length) return "Add at least one exercise.";
    if (
      this.form.exercises.some(
        (ex) => !ex.name?.trim() || !ex.sets || !ex.reps?.trim(),
      )
    ) {
      return "Fill in name, sets, and target reps for every exercise.";
    }
    return "";
  }

  ngOnDestroy(): void {
    this.weekRequest?.unsubscribe();
    this.request?.unsubscribe();
    this.optionsRequest?.unsubscribe();
    this.packsRequest?.unsubscribe();
    this.profileRequest?.unsubscribe();
    this.detailRequest?.unsubscribe();
    this.searchSubscription?.unsubscribe();
  }
}
