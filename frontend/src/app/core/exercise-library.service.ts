import { Injectable } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { Observable, shareReplay, tap } from "rxjs";
import {
  ExerciseLibrary,
  LibraryExercise,
  normalizeExerciseName,
} from "./exercise-library.models";

@Injectable({ providedIn: "root" })
export class ExerciseLibraryService {
  private request?: Observable<ExerciseLibrary>;
  private ids = new Map<string, LibraryExercise>();
  private names = new Map<string, LibraryExercise | null>();
  private legacy: Record<string, string> = {};
  constructor(private http: HttpClient) {}

  load(): Observable<ExerciseLibrary> {
    return (this.request ??= this.http
      .get<ExerciseLibrary>("assets/exercise-library/catalog.json")
      .pipe(
        tap((data) => {
          this.ids.clear();
          this.names.clear();
          this.legacy = data.legacyKeys;
          for (const row of data.exercises) {
            this.ids.set(row.id, row);
            for (const name of [row.name, ...row.aliases]) {
              const key = normalizeExerciseName(name);
              const previous = this.names.get(key);
              // An ambiguous variation needs an explicit selection from the library.
              this.names.set(
                key,
                previous && previous.id !== row.id
                  ? null
                  : previous === null
                    ? null
                    : row,
              );
            }
          }
        }),
        shareReplay({ bufferSize: 1, refCount: false }),
      ));
  }

  resolve(name: string, key = ""): LibraryExercise | undefined {
    if (key === "none") return undefined;
    return key
      ? this.ids.get(this.legacy[key] || key)
      : this.names.get(normalizeExerciseName(name)) || undefined;
  }
}
