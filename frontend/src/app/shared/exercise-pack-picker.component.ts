import { Component, EventEmitter, Input, Output } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { ExercisePack } from "../models/models";
import { IconComponent } from "./icon.component";

@Component({
  selector: "app-exercise-pack-picker",
  standalone: true,
  imports: [CommonModule, FormsModule, IconComponent],
  templateUrl: "./exercise-pack-picker.component.html",
})
export class ExercisePackPickerComponent {
  @Input() packs: ExercisePack[] = [];
  @Input() manage = false;
  @Input() actionLabel = "Use pack";
  @Output() chosen = new EventEmitter<ExercisePack>();
  @Output() edited = new EventEmitter<ExercisePack>();
  search = "";
  category = "";
  source = "all";
  page = 0;
  readonly pageSize = 12;

  get categories(): string[] {
    return [...new Set(this.packs.map((pack) => pack.category))].sort();
  }
  get filtered(): ExercisePack[] {
    const search = this.search.trim().toLocaleLowerCase();
    return this.packs.filter(
      (pack) =>
        (!this.category || pack.category === this.category) &&
        (this.source === "all" ||
          (this.source === "starter") === pack.is_starter) &&
        (!search ||
          [
            pack.title,
            pack.category,
            ...pack.exercises.map((exercise) => exercise.name),
          ]
            .join(" ")
            .toLocaleLowerCase()
            .includes(search)),
    );
  }
  get visible(): ExercisePack[] {
    return this.filtered.slice(
      this.page * this.pageSize,
      (this.page + 1) * this.pageSize,
    );
  }
  get pages(): number {
    return Math.max(1, Math.ceil(this.filtered.length / this.pageSize));
  }
  clear(): void {
    this.search = "";
    this.category = "";
    this.source = "all";
    this.page = 0;
  }
}

