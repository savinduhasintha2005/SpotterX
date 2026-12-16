import {
  ChangeDetectorRef,
  Component,
  ElementRef,
  Input,
  NgZone,
  OnChanges,
  OnDestroy,
  OnInit,
  ViewChild,
} from "@angular/core";
import { CommonModule } from "@angular/common";
import { Subscription } from "rxjs";
import type { GymViewer, View } from "pixelwizards-gym-motion/three";
import { ExerciseLibraryService } from "../core/exercise-library.service";
import { LibraryExercise } from "../core/exercise-library.models";
import { GlideSelectComponent, GlideSelectOption } from "./glide-select.component";
import { IconComponent } from "./icon.component";

@Component({
  selector: "app-exercise-demo",
  standalone: true,
  imports: [CommonModule, GlideSelectComponent, IconComponent],
  templateUrl: "./exercise-demo.component.html",
})
export class ExerciseDemoComponent implements OnInit, OnChanges, OnDestroy {
  @Input() exerciseName = "";
  @Input() demoKey = "";
  @Input() record?: LibraryExercise;
  @Input() compact = false;
  @ViewChild("viewer") dialog!: ElementRef<HTMLDialogElement>;
  @ViewChild("stage") stage!: ElementRef<HTMLDivElement>;
  demo?: LibraryExercise;
  loading = true;
  loadFailed = false;
  imageFailed = false;
  expanded = false;
  preparing = false;
  renderFailed = false;
  animationFailed = false;
  animationPlaying = false;
  previewKind: "animation" | "3d" = "animation";
  playing = false;
  recording = false;
  speed = 1;
  view: View | "back" = "angle";
  readonly viewOptions: GlideSelectOption<View | "back">[] = [
    { value: "angle", label: "Angle", tag: "3/4" },
    { value: "front", label: "Front", tag: "0°" },
    { value: "side", label: "Side", tag: "90°" },
    { value: "back", label: "Back", tag: "180°" },
  ];
  readonly speedOptions: GlideSelectOption<number>[] = [
    { value: 0.5, label: "0.5×", tag: "Slow" },
    { value: 1, label: "1×", tag: "Normal" },
    { value: 1.5, label: "1.5×", tag: "Fast" },
  ];
  readonly canRecord =
    typeof MediaRecorder !== "undefined" &&
    typeof HTMLCanvasElement.prototype.captureStream === "function";
  private static active?: ExerciseDemoComponent;
  private renderer?: GymViewer;
  private subscription?: Subscription;
  private epoch = 0;
  private media?: MediaRecorder;
  private recordingTimer?: ReturnType<typeof setTimeout>;
  private motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  private visibility = () => {
    if (document.hidden) this.pause();
  };
  private onReducedMotion = () => {
    if (this.motion.matches) this.pause();
  };

  constructor(
    public library: ExerciseLibraryService,
    private zone: NgZone,
    private cdr: ChangeDetectorRef,
  ) {}

  ngOnInit(): void {
    if (!this.record) this.load();
    this.motion.addEventListener("change", this.onReducedMotion);
    document.addEventListener("visibilitychange", this.visibility);
  }

  ngOnChanges(): void {
    this.demo =
      this.record || this.library.resolve(this.exerciseName, this.demoKey);
    this.imageFailed = false;
    if (this.record) this.loading = false;
    if (this.expanded) this.close();
  }

  load(): void {
    this.loading = true;
    this.loadFailed = false;
    this.subscription?.unsubscribe();
    this.subscription = this.library.load().subscribe({
      next: () => {
        this.demo =
          this.record || this.library.resolve(this.exerciseName, this.demoKey);
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: () => {
        this.loading = false;
        this.loadFailed = true;
        this.cdr.markForCheck();
      },
    });
  }

  async open(
    kind: "animation" | "3d" = this.demo?.animation ? "animation" : "3d",
  ): Promise<void> {
    if (
      !this.demo ||
      (kind === "animation" ? !this.demo.animation : !this.demo.motionId)
    )
      return;
    ExerciseDemoComponent.active?.close();
    ExerciseDemoComponent.active = this;
    this.expanded = true;
    this.previewKind = kind;
    this.preparing = kind === "3d";
    this.renderFailed = false;
    this.animationFailed = false;
    this.animationPlaying = kind === "animation" && !this.motion.matches;
    this.playing = kind === "3d" && !this.motion.matches;
    this.speed = 1;
    this.view = "angle";
    this.dialog.nativeElement.showModal();
    const epoch = ++this.epoch;
    if (kind === "animation") return;
    try {
      const { createExerciseViewer } =
        await import("../core/exercise-motion-renderer");
      if (!this.expanded || this.epoch !== epoch) return;
      this.renderer = this.zone.runOutsideAngular(() =>
        createExerciseViewer(
          this.stage.nativeElement,
          this.demo!,
          this.playing,
        ),
      );
      await this.renderer.ready;
      if (!this.expanded || this.epoch !== epoch) return;
      if (!this.playing)
        this.zone.runOutsideAngular(() =>
          this.renderer?.seek(this.renderer.scene?.peakTime || 0),
        );
      this.preparing = false;
      this.cdr.markForCheck();
    } catch {
      if (this.epoch !== epoch) return;
      this.preparing = false;
      this.renderFailed = true;
      this.renderer?.dispose();
      this.renderer = undefined;
      this.cdr.markForCheck();
    }
  }

  pause(): void {
    this.playing = false;
    this.animationPlaying = false;
    this.zone.runOutsideAngular(() => this.renderer?.pause());
  }
  toggle(): void {
    this.playing = !this.playing;
    this.zone.runOutsideAngular(() =>
      this.playing ? this.renderer?.play() : this.renderer?.pause(),
    );
  }
  changeSpeed(): void {
    this.zone.runOutsideAngular(() =>
      this.renderer?.setSpeed(Number(this.speed)),
    );
  }
  onViewSelect(next: string | number | null): void {
    if (next === "angle" || next === "front" || next === "side" || next === "back") {
      this.view = next;
      this.changeView();
    }
  }

  onSpeedSelect(next: string | number | null): void {
    const parsed = typeof next === "number" ? next : Number(next);
    if (!Number.isNaN(parsed) && parsed > 0) {
      this.speed = parsed;
      this.changeSpeed();
    }
  }

  changeView(): void {
    this.zone.runOutsideAngular(() =>
      this.renderer?.setView(this.view === "back" ? 180 : this.view),
    );
  }

  closeFromBackdrop(event: MouseEvent): void {
    if (event.target === this.dialog.nativeElement) this.close();
  }
  close(): void {
    this.dialog?.nativeElement.close();
    this.onClosed();
  }
  onClosed(): void {
    this.expanded = false;
    this.animationPlaying = false;
    ++this.epoch;
    clearTimeout(this.recordingTimer);
    if (this.media && this.media.state !== "inactive") this.media.stop();
    this.recording = false;
    this.zone.runOutsideAngular(() => {
      this.renderer?.dispose();
      this.renderer?.renderer.forceContextLoss();
    });
    this.renderer = undefined;
    if (ExerciseDemoComponent.active === this)
      ExerciseDemoComponent.active = undefined;
  }

  saveClip(): void {
    if (!this.renderer || this.recording || !this.canRecord || !this.demo)
      return;
    const canvas = this.renderer.canvas;
    const mime = [
      "video/webm;codecs=vp9",
      "video/webm;codecs=vp8",
      "video/mp4",
    ].find((type) => MediaRecorder.isTypeSupported(type));
    if (!mime) return;
    const stream = canvas.captureStream(24);
    const chunks: BlobPart[] = [];
    const epoch = this.epoch;
    try {
      const recorder = new MediaRecorder(stream, {
        mimeType: mime,
        videoBitsPerSecond: 2000000,
      });
      this.media = recorder;
      recorder.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        this.zone.run(() => (this.recording = false));
        if (!this.expanded || this.epoch !== epoch || !chunks.length) return;
        const url = URL.createObjectURL(new Blob(chunks, { type: mime }));
        const link = document.createElement("a");
        link.href = url;
        link.download = `${this.demo!.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.${mime.includes("mp4") ? "mp4" : "webm"}`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      };
      recorder.onerror = () => {
        stream.getTracks().forEach((track) => track.stop());
        this.zone.run(() => (this.recording = false));
      };
      this.recording = true;
      this.playing = true;
      this.speed = 1;
      this.zone.runOutsideAngular(() => {
        this.renderer!.setSpeed(1);
        this.renderer!.seek(0);
        this.renderer!.play();
      });
      recorder.start();
      this.recordingTimer = setTimeout(
        () => {
          if (recorder.state !== "inactive") recorder.stop();
        },
        Math.min(8, this.renderer.repSeconds || 4) * 1000,
      );
    } catch {
      stream.getTracks().forEach((track) => track.stop());
      this.recording = false;
    }
  }

  ngOnDestroy(): void {
    this.close();
    this.subscription?.unsubscribe();
    this.motion.removeEventListener("change", this.onReducedMotion);
    document.removeEventListener("visibilitychange", this.visibility);
  }
}

