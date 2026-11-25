import { Injectable } from "@angular/core";
import { HttpErrorResponse } from "@angular/common/http";
import { Subject } from "rxjs";

@Injectable({ providedIn: "root" })
export class UiService {
  message = "";
  messageType = "success";
  changed = new Subject<void>();
  gymChanged = new Subject<void>();
  private timer?: ReturnType<typeof setTimeout>;

  success(message: string): void {
    this.show(message, "success");
    this.changed.next();
  }

  error(error: unknown): void {
    let message = "Something went wrong. Please try again.";
    if (error instanceof HttpErrorResponse) {
      if (error.status === 0 || error.status === 504) {
        message =
          "SpotterX could not be reached. Check your connection and try again.";
      } else if (typeof error.error?.detail === "string") {
        message = error.error.detail;
      } else if (typeof error.error?.detail?.message === "string") {
        message = error.error.detail.message;
      } else if (Array.isArray(error.error?.detail)) {
        message = error.error.detail
          .map((item: { msg: string }) => item.msg)
          .join(" ");
      }
    }
    this.show(message, "error");
  }

  show(message: string, type: string): void {
    this.message = message;
    this.messageType = type;
    clearTimeout(this.timer);
    this.timer = setTimeout(() => {
      this.message = "";
    }, 7000);
  }
}

export function localDate(value = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Colombo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(value);
}

export function initials(name: string): string {
  return name
    .split(" ")
    .filter((part) => part.length > 0)
    .slice(0, 2)
    .map((part) => part[0])
    .join("");
}
