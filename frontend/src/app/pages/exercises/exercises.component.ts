import { Component } from "@angular/core";
import { ExerciseLibraryComponent } from "../../shared/exercise-library.component";

@Component({
  selector: "app-exercises",
  standalone: true,
  imports: [ExerciseLibraryComponent],
  templateUrl: "./exercises.component.html",
  styleUrl: "./exercises.component.scss",
})
export class ExercisesComponent {}
