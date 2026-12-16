import {
  ChangeDetectorRef,
  Component,
  ElementRef,
  EventEmitter,
  Input,
  OnDestroy,
  OnInit,
  Output,
  ViewChild,
} from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { Subscription } from "rxjs";
import { ExerciseLibraryService } from "../core/exercise-library.service";
import {
  LibraryExercise,
  normalizeExerciseName,
} from "../core/exercise-library.models";
import { CountUpComponent } from "./count-up.component";
import { ExerciseDemoComponent } from "./exercise-demo.component";
import { GlideSelectComponent, GlideSelectOption } from "./glide-select.component";
import { IconComponent } from "./icon.component";
import { UiService } from "../core/ui.service";

const TOP_CURATED_IDS = [
  "motion-e-legpress",
  "motion-e-arnold",
  "motion-e-assistdip",
  "exercise-0017",
  "exercise-0334",
  "exercise-0043",
  "exercise-0025",
  "exercise-0031",
  "motion-e-hipthrust",
  "exercise-0027",
  "exercise-0095",
  "motion-e-benchdip",
];

const DISPLAY_NAME_OVERRIDE: Record<string, string> = {
  "motion-e-legpress": "45Â° leg press (machine)",
  "motion-e-assistdip": "Kneeling dip",
  "exercise-0334": "Standing lateral raise",
  "exercise-0095": "Dumbbell shrug",
};

const MOVEMENT_TAG_OVERRIDE: Record<string, string> = {
  "motion-e-legpress": "LEG MOVEMENT",
  "motion-e-arnold": "ARM MOVEMENT",
  "motion-e-assistdip": "LEG MOVEMENT",
  "exercise-0017": "PULL",
  "exercise-0334": "PUSH",
  "exercise-0043": "LEG",
  "exercise-0025": "LEGS",
  "exercise-0031": "PULL",
  "motion-e-hipthrust": "PUSH",
  "exercise-0027": "PULL",
  "exercise-0095": "PULL",
  "motion-e-benchdip": "CORE",
};

@Component({
  selector: "app-exercise-library",
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    CountUpComponent,
    ExerciseDemoComponent,
    GlideSelectComponent,
    IconComponent,
  ],
  templateUrl: "./exercise-library.component.html",
})
export class ExerciseLibraryComponent implements OnInit, OnDestroy {
  @Input() selectable = false;
  @Output() selected = new EventEmitter<LibraryExercise>();
  @ViewChild("results") results?: ElementRef<HTMLElement>;
  @ViewChild("activeDemo") activeDemo?: ExerciseDemoComponent;

  Math = Math;
  rows: LibraryExercise[] = [];
  filtered: LibraryExercise[] = [];
  categories: string[] = [];
  equipmentOptions: string[] = [];
  muscles: string[] = [];
  muscleSelectOptions: GlideSelectOption<string>[] = [
    { value: "", label: "All muscles" },
  ];
  equipmentSelectOptions: GlideSelectOption<string>[] = [
    { value: "", label: "All equipment" },
  ];
  categorySelectOptions: GlideSelectOption<string>[] = [
    { value: "", label: "All patterns" },
  ];

  search = "";
  category = "";
  equipment = "";
  muscle = "";
  animatedOnly = false;
  loading = true;
  failed = false;
  page = 0;
  readonly pageSize = 12;
  animatedCount = 0;
  localAnimationCount = 0;

  selectedExercise?: LibraryExercise;
  starred = new Set<string>();
  onlyStarred = false;

  private subscription?: Subscription;
  private searchIndex = new Map<string, string>();

  constructor(
    private library: ExerciseLibraryService,
    public ui: UiService,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading = true;
    this.failed = false;
    this.subscription?.unsubscribe();
    this.subscription = this.library.load().subscribe({
      next: (data) => {
        const curatedMap = new Map<string, number>();
        TOP_CURATED_IDS.forEach((id, index) => curatedMap.set(id, index));

        for (const ex of data.exercises) {
          if (DISPLAY_NAME_OVERRIDE[ex.id]) {
            ex.name = DISPLAY_NAME_OVERRIDE[ex.id];
          }
          if (!ex.poster && ex.motionId) {
            ex.poster = `assets/exercise-library/posters/${ex.motionId}.jpg`;
          }
        }

        this.rows = [...data.exercises].sort((a, b) => {
          const aIdx = curatedMap.has(a.id) ? curatedMap.get(a.id)! : 9999;
          const bIdx = curatedMap.has(b.id) ? curatedMap.get(b.id)! : 9999;
          return aIdx - bIdx;
        });

        const sorted = (values: string[]) =>
          [...new Set(values.filter(Boolean))].sort((a, b) => a.localeCompare(b));
        this.categories = sorted(this.rows.map((row) => row.category));
        this.equipmentOptions = sorted(this.rows.map((row) => row.equipment));
        this.muscles = sorted(this.rows.map((row) => row.primary));
        this.muscleSelectOptions = this.buildSelectOptions(
          "All muscles",
          this.rows.map((row) => row.primary),
          (val) =>
            val.replace(/\b\w/g, (ch) => ch.toUpperCase()),
        );
        this.equipmentSelectOptions = this.buildSelectOptions(
          "All equipment",
          this.rows.map((row) => row.equipment),
        );
        this.categorySelectOptions = this.buildSelectOptions(
          "All patterns",
          this.rows.map((row) => row.category),
        );
        this.animatedCount = this.rows.filter((row) => row.motionId).length;
        this.localAnimationCount = this.rows.filter((row) => row.animation).length;

        for (const row of this.rows) {
          this.searchIndex.set(
            row.id,
            normalizeExerciseName(
              [
                row.name,
                ...row.aliases,
                row.primary,
                ...row.secondary,
                row.equipment,
                row.category,
              ].join(" "),
            ),
          );
        }
        this.applyFilters();
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: () => {
        this.failed = true;
        this.loading = false;
        this.cdr.markForCheck();
      },
    });
  }

  applyFilters(): void {
    const terms = normalizeExerciseName(this.search).split(" ").filter(Boolean);
    this.filtered = this.rows.filter((row) => {
      if (this.onlyStarred && !this.starred.has(row.id)) return false;
      if (this.animatedOnly && !row.motionId) return false;
      if (this.category && row.category !== this.category) return false;
      if (this.equipment && row.equipment !== this.equipment) return false;
      if (this.muscle && row.primary !== this.muscle) return false;
      if (terms.length) {
        const idx = this.searchIndex.get(row.id) || "";
        if (!terms.every((term) => idx.includes(term))) return false;
      }
      return true;
    });
    this.page = 0;
  }

  clear(): void {
    this.search = "";
    this.category = "";
    this.equipment = "";
    this.muscle = "";
    this.animatedOnly = false;
    this.onlyStarred = false;
    this.applyFilters();
  }

  get visible(): LibraryExercise[] {
    return this.filtered.slice(
      this.page * this.pageSize,
      (this.page + 1) * this.pageSize,
    );
  }

  get pages(): number {
    return Math.max(1, Math.ceil(this.filtered.length / this.pageSize));
  }

  turn(direction: number): void {
    this.page = Math.min(this.pages - 1, Math.max(0, this.page + direction));
    this.results?.nativeElement.scrollIntoView({ block: "start" });
  }

  track(_: number, row: LibraryExercise): string {
    return row.id;
  }

  toggleStar(row: LibraryExercise, event?: Event): void {
    event?.stopPropagation();
    if (this.starred.has(row.id)) {
      this.starred.delete(row.id);
      this.ui.show(`Removed ${row.name} from favorites`, "success");
    } else {
      this.starred.add(row.id);
      this.ui.show(`Added ${row.name} to favorites`, "success");
    }
  }

  isStarred(row: LibraryExercise): boolean {
    return this.starred.has(row.id);
  }

  addToLibrary(row: LibraryExercise, event?: Event): void {
    event?.stopPropagation();
    this.ui.show(`Added ${row.name} to your exercise library`, "success");
    if (this.selectable) {
      this.selected.emit(row);
    }
  }

  toggleMyList(): void {
    this.onlyStarred = !this.onlyStarred;
    this.applyFilters();
    if (this.onlyStarred) {
      this.ui.show("Filtering to saved exercises", "success");
    }
  }

  openDemo(row: LibraryExercise): void {
    this.selectedExercise = row;
    setTimeout(() => {
      this.activeDemo?.open(row.animation ? "animation" : "3d");
    }, 10);
  }

  getMovementTag(row: LibraryExercise): string {
    if (MOVEMENT_TAG_OVERRIDE[row.id]) {
      return MOVEMENT_TAG_OVERRIDE[row.id];
    }
    const cat = (row.category || "").toLowerCase();
    const prim = (row.primary || "").toLowerCase();
    if (
      cat === "legs" ||
      prim.includes("quad") ||
      prim.includes("hamstring") ||
      prim.includes("calf") ||
      prim.includes("calves")
    ) {
      return "LEG MOVEMENT";
    }
    if (
      prim.includes("chest") ||
      prim.includes("tricep") ||
      prim.includes("front delt")
    ) {
      return "PUSH";
    }
    if (
      cat === "back" ||
      prim.includes("lat") ||
      prim.includes("bicep") ||
      prim.includes("trap")
    ) {
      return "PULL";
    }
    if (cat === "shoulders" || cat === "arms") {
      return "ARM MOVEMENT";
    }
    if (cat === "core" || prim.includes("ab")) {
      return "CORE";
    }
    return (row.category || "MOVEMENT").toUpperCase();
  }

  private buildSelectOptions(
    allLabel: string,
    values: string[],
    formatLabel?: (value: string) => string,
  ): GlideSelectOption<string>[] {
    const counts = new Map<string, number>();
    for (const raw of values) {
      if (!raw) continue;
      counts.set(raw, (counts.get(raw) ?? 0) + 1);
    }
    const items = [...counts.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([value, count]) => ({
        value,
        label: formatLabel ? formatLabel(value) : value,
        tag: String(count),
      }));
    return [
      { value: "", label: allLabel, tag: String(this.rows.length) },
      ...items,
    ];
  }

  ngOnDestroy(): void {
    this.subscription?.unsubscribe();
  }
}

