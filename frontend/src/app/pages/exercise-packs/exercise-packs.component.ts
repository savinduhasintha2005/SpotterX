import { ChangeDetectorRef, Component, OnDestroy, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { Router } from "@angular/router";
import { Subscription } from "rxjs";
import { ApiService } from "../../core/api.service";
import { AuthService } from "../../core/auth.service";
import { UiService } from "../../core/ui.service";
import { ExercisePack } from "../../models/models";
import {
  emptyPackForm,
  packForm,
  workoutCategories,
} from "../../core/workout-forms";
import { IconComponent } from "../../shared/icon.component";
import { ExerciseEditorComponent } from "../../shared/exercise-editor.component";
import { ExercisePackPickerComponent } from "../../shared/exercise-pack-picker.component";

@Component({
  selector: "app-exercise-packs",
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    IconComponent,
    ExerciseEditorComponent,
    ExercisePackPickerComponent,
  ],
  templateUrl: "./exercise-packs.component.html",
  styleUrl: "./exercise-packs.component.scss",
})
export class ExercisePacksComponent implements OnInit, OnDestroy {
  packs: ExercisePack[] = [];
  loading = true;
  failed = false;
  saving = false;
  showEditor = false;
  editingId: number | string | null = null;
  form = emptyPackForm();
  readonly categories = workoutCategories;
  private request?: Subscription;

  constructor(
    private api: ApiService,
    public auth: AuthService,
    private ui: UiService,
    private router: Router,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.request?.unsubscribe();
    this.loading = true;
    this.failed = false;
    this.request = this.api
      .all<ExercisePack>("/exercise-packs", 500)
      .subscribe({
        next: (packs) => {
          this.packs = packs;
          this.loading = false;
          this.cdr.markForCheck();
        },
        error: (error) => {
          this.loading = false;
          this.failed = true;
          this.ui.error(error);
          this.cdr.markForCheck();
        },
      });
  }

  choose(pack: ExercisePack): void {
    if (this.auth.user?.role === "owner") this.openEditor(pack);
    else
      this.router.navigate(["/workouts"], {
        queryParams: { add: "true", pack: pack.id },
      });
  }

  openEditor(pack?: ExercisePack, edit = false): void {
    if (this.auth.user?.role !== "owner") return;
    this.editingId = pack && edit && !pack.is_starter ? pack.id : null;
    this.form = pack ? packForm(pack) : emptyPackForm();
    if (pack && !edit && !pack.is_starter)
      this.form.title = (pack.title + " copy").slice(0, 100);
    this.showEditor = true;
  }

  save(): void {
    if (this.saving) return;
    this.saving = true;
    const request = this.editingId
      ? this.api.patch<ExercisePack>(
          "/exercise-packs/" + this.editingId,
          this.form,
        )
      : this.api.post<ExercisePack>("/exercise-packs", this.form);
    request.subscribe({
      next: () => {
        this.saving = false;
        this.showEditor = false;
        this.ui.success(
          "Exercise pack saved. Your coaches can use it for member plans.",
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
    this.request?.unsubscribe();
  }
}
