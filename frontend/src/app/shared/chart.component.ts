import { Component, Input } from "@angular/core";
import { CommonModule } from "@angular/common";
import { ChartPoint } from "../models/models";

@Component({
  selector: "app-chart",
  standalone: true,
  imports: [CommonModule],
  templateUrl: "./chart.component.html",
  styleUrl: "./chart.component.css",
})
export class ChartComponent {
  Number = Number;
  @Input() points: ChartPoint[] = [];
  @Input() mode = "bar";
  @Input() unit = "";

  get maximum(): number {
    return Math.max(1, ...this.points.map((point) => Number(point.value)));
  }

  get minimum(): number {
    if (this.mode === "line") {
      return Math.max(
        0,
        Math.min(...this.points.map((point) => Number(point.value))) - 2,
      );
    }
    return 0;
  }

  y(value: number): number {
    return (
      142 -
      ((Number(value) - this.minimum) / (this.maximum - this.minimum || 1)) *
        120
    );
  }

  x(index: number): number {
    return 28 + (index / Math.max(1, this.points.length - 1)) * 544;
  }

  get line(): string {
    return this.points
      .map((point, index) => this.x(index) + "," + this.y(point.value))
      .join(" ");
  }
}
