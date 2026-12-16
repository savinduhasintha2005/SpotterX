import {
  Component,
  ElementRef,
  Input,
  OnDestroy,
  OnInit,
  SkipSelf,
  ViewChild,
} from "@angular/core";
import { CommonModule } from "@angular/common";
import { ControlContainer, FormsModule } from "@angular/forms";
import { Subscription } from "rxjs";
import { Exercise } from "../models/models";
import { ExerciseLibraryService } from "../core/exercise-library.service";
import { LibraryExercise } from "../core/exercise-library.models";
import { emptyExercise } from "../core/workout-forms";
import { IconComponent } from "./icon.component";
import { ExerciseDemoComponent } from "./exercise-demo.component";
import { ExerciseLibraryComponent } from "./exercise-library.component";

@Component({
  selector: "app-exercise-editor",
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    IconComponent,
    ExerciseDemoComponent,
    ExerciseLibraryComponent,
  ],
  templateUrl: "./exercise-editor.component.html",
  viewProviders: [
    {
      provide: ControlContainer,
      useFactory: (parent: ControlContainer) => parent,
      deps: [[new SkipSelf(), ControlContainer]],
    },
  ],
})
export class ExerciseEditorComponent implements OnInit, OnDestroy {
  @Input({ required: true }) exercises: Exercise[] = [];
  @Input() disabled = false;
  @ViewChild("libraryDialog") libraryDialog!: ElementRef<HTMLDialogElement>;
  exerciseDemos: LibraryExercise[] = [];
  showLibrary = false;
  private libraryTarget = -1;
  private request?: Subscription;
  private controlIds = new WeakMap<Exercise, number>();
  private nextControlId = 0;

  constructor(public library: ExerciseLibraryService) {}

  ngOnInit(): void {
    this.request = this.library.load().subscribe({
      next: (data) => (this.exerciseDemos = data.exercises),
      error: () => {},
    });
  }

  findDemo(name: string, key = ""): LibraryExercise | undefined {
    return this.library.resolve(name, key);
  }

  controlName(exercise: Exercise, field: string): string {
    let id = this.controlIds.get(exercise);
    if (id === undefined) {
      id = this.nextControlId++;
      this.controlIds.set(exercise, id);
    }
    // Reordering must move the same form controls with their exercise. Index
    // names can make Angular attach another exercise's values to these inputs.
    return `lineup-${id}-${field}`;
  }

  nameChanged(exercise: Exercise): void {
    // A hand-edited name must not keep a preview for a different movement.
    exercise.demo_key = "";
  }

  openLibrary(index = -1): void {
    if (this.disabled) return;
    this.libraryTarget = index;
    this.showLibrary = true;
    this.libraryDialog.nativeElement.showModal();
  }

  closeLibrary(): void {
    this.libraryDialog.nativeElement.close();
    this.showLibrary = false;
  }

  chooseExercise(row: LibraryExercise): void {
    if (this.disabled) return;
    let index = this.libraryTarget;
    if (index < 0 && this.exercises.length === 1 && !this.exercises[0].name)
      index = 0;
    if (index < 0) {
      if (this.exercises.length >= 30) return;
      this.addExercise();
      index = this.exercises.length - 1;
    }
    const existing = this.exercises[index];
    if (!existing) return;
    const previous = this.library.resolve(
      existing.name,
      existing.demo_key || "",
    );
    const guidance = row.instructions.join("\n");
    const customGuidance =
      existing.instructions &&
      existing.instructions !== previous?.instructions.join("\n");
    Object.assign(existing, {
      name: row.name,
      demo_key: row.id,
      instructions: customGuidance
        ? existing.instructions
        : guidance.length <= 1000
          ? guidance
          : "",
    });
    this.closeLibrary();
  }

  addExercise(): void {
    if (!this.disabled && this.exercises.length < 30)
      this.exercises.push(emptyExercise());
  }

  removeExercise(index: number): void {
    if (!this.disabled && this.exercises.length > 1)
      this.exercises.splice(index, 1);
  }

  moveExercise(index: number, direction: number): void {
    const target = index + direction;
    if (this.disabled || target < 0 || target >= this.exercises.length) return;
    [this.exercises[index], this.exercises[target]] = [
      this.exercises[target],
      this.exercises[index],
    ];
  }

  ngOnDestroy(): void {
    this.request?.unsubscribe();
  }
}
