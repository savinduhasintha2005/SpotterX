import {
  afterNextRender,
  ChangeDetectorRef,
  Component,
  DestroyRef,
  ElementRef,
  inject,
  Injector,
  OnInit,
  ViewChild,
} from "@angular/core";
import { takeUntilDestroyed } from "@angular/core/rxjs-interop";
import { CommonModule } from "@angular/common";
import {
  AbstractControl,
  FormControl,
  FormGroup,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from "@angular/forms";
import { HttpErrorResponse } from "@angular/common/http";
import { ActivatedRoute, Router, RouterLink } from "@angular/router";
import { AuthService } from "../../core/auth.service";
import { UiService } from "../../core/ui.service";
import { IconComponent } from "../../shared/icon.component";
import { PortalRole } from "../../models/models";

type AuthField = "name" | "email" | "password" | "confirmPassword";
const fields: AuthField[] = ["name", "email", "password", "confirmPassword"];

function requiredText(control: AbstractControl): ValidationErrors | null {
  return String(control.value || "").trim() ? null : { required: true };
}

function ownerName(control: AbstractControl): ValidationErrors | null {
  const length = Array.from(String(control.value || "").trim()).length;
  if (!length) return { required: true };
  if (length < 2) return { minlength: true };
  return length > 100 ? { maxlength: true } : null;
}

function registrationPassword(
  control: AbstractControl,
): ValidationErrors | null {
  // Match the API's whitespace normalization and UTF-8 password limit.
  const value = String(control.value || "").trim();
  if (!value) return { required: true };
  const errors: ValidationErrors = {};
  if (Array.from(value).length < 12) errors["minlength"] = true;
  if (Array.from(value).length > 72) errors["maxlength"] = true;
  if (new TextEncoder().encode(value).length > 72)
    errors["passwordSize"] = true;
  if (!/[A-Za-z]/.test(value)) errors["letter"] = true;
  if (!/[0-9]/.test(value)) errors["number"] = true;
  return Object.keys(errors).length ? errors : null;
}

function matchingPasswords(group: AbstractControl): ValidationErrors | null {
  const password = group.get("password")?.value.trim();
  const confirmation = group.get("confirmPassword")?.value.trim();
  return confirmation && password !== confirmation
    ? { passwordMismatch: true }
    : null;
}

@Component({
  selector: "app-auth",
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink, IconComponent],
  templateUrl: "./auth.component.html",
  styleUrls: ["./auth.component.scss", "./auth-form.scss"],
})
export class AuthComponent implements OnInit {
  registerMode = false;
  adminPortal = false;
  role: PortalRole | null = null;
  readonly portals: {
    role: PortalRole;
    title: string;
    icon: string;
    description: string;
  }[] = [
    {
      role: "member",
      title: "Member",
      icon: "user",
      description: "Your workouts, your progress, your next goal.",
    },
    {
      role: "coach",
      title: "Coach",
      icon: "dumbbell",
      description: "Welcome members and guide their progress.",
    },
    {
      role: "owner",
      title: "Gym owner",
      icon: "building",
      description: "Manage your branches, members and coaching team.",
    },
  ];
  private destroyRef = inject(DestroyRef);
  private injector = inject(Injector);
  @ViewChild("authFormElement", { read: ElementRef })
  private formElement?: ElementRef<HTMLFormElement>;
  form = new FormGroup({
    name: new FormControl("", { nonNullable: true }),
    email: new FormControl("", {
      nonNullable: true,
      validators: [requiredText, Validators.email, Validators.maxLength(254)],
    }),
    password: new FormControl("", {
      nonNullable: true,
      validators: [requiredText, Validators.maxLength(200)],
    }),
    confirmPassword: new FormControl("", { nonNullable: true }),
  });
  submitted = false;
  errorMessage = "";
  serverErrors: Partial<Record<AuthField, string>> = {};
  showPassword = false;
  showConfirmPassword = false;
  busy = false;
  year = new Date().getFullYear();
  constructor(
    private changeDetector: ChangeDetectorRef,
    public auth: AuthService,
    private router: Router,
    private route: ActivatedRoute,
    private ui: UiService,
  ) {}
  ngOnInit(): void {
    for (const field of fields) {
      this.form.controls[field].valueChanges
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe(() => {
          delete this.serverErrors[field];
          this.errorMessage = "";
        });
    }
    this.adminPortal = this.route.snapshot.data["adminPortal"] === true;
    this.route.queryParamMap
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((params) => {
        this.registerMode =
          !this.adminPortal && params.get("mode") === "register";
        const role = params.get("role");
        this.role =
          !this.adminPortal &&
          this.portals.some((portal) => portal.role === role)
            ? (role as PortalRole)
            : this.registerMode
              ? "owner"
              : null;
        this.form.controls.name.setValidators(
          this.registerMode ? ownerName : null,
        );
        this.form.controls.email.setValidators([
          requiredText,
          (control) =>
            this.adminPortal && control.value?.trim().toLowerCase() === "admin"
              ? null
              : Validators.email(control),
          Validators.maxLength(254),
        ]);
        this.form.controls.password.setValidators(
          this.registerMode
            ? registrationPassword
            : [requiredText, Validators.maxLength(200)],
        );
        this.form.controls.confirmPassword.setValidators(
          this.registerMode ? requiredText : null,
        );
        this.form.setValidators(this.registerMode ? matchingPasswords : null);
        const { name, email } = this.form.getRawValue();
        this.form.reset({ name, email, password: "", confirmPassword: "" });
        this.submitted = false;
        this.errorMessage = "";
        this.serverErrors = {};
        this.showPassword = false;
        this.showConfirmPassword = false;
      });
  }
  get portalLabel(): string {
    return (
      this.portals.find((portal) => portal.role === this.role)?.title || ""
    );
  }
  get portalIcon(): string {
    return (
      this.portals.find((portal) => portal.role === this.role)?.icon || "shield"
    );
  }
  get passwordRules(): { label: string; met: boolean }[] {
    const value = this.form.controls.password.value.trim();
    return [
      { label: "At least 12 characters", met: Array.from(value).length >= 12 },
      { label: "At least one letter (A–Z)", met: /[A-Za-z]/.test(value) },
      { label: "At least one number (0–9)", met: /[0-9]/.test(value) },
    ];
  }
  normalize(field: "name" | "email"): void {
    const control = this.form.controls[field];
    const value = control.value.trim();
    if (value !== control.value) control.setValue(value);
  }
  fieldMessage(field: AuthField): string {
    if (this.serverErrors[field]) return this.serverErrors[field]!;
    const control = this.form.controls[field];
    if (!control.touched && !this.submitted) return "";
    if (control.hasError("required")) {
      return {
        name: "Enter your full name.",
        email: "Enter your email address.",
        password: "Enter your password.",
        confirmPassword: "Confirm your password.",
      }[field];
    }
    if (field === "name") {
      if (control.hasError("minlength"))
        return "Use at least 2 characters for your name.";
      if (control.hasError("maxlength"))
        return "Keep your name to 100 characters or fewer.";
    }
    if (field === "email") {
      if (control.hasError("maxlength"))
        return "Keep your email address to 254 characters or fewer.";
      if (control.hasError("email"))
        return "Enter a valid email address, such as you@example.com.";
    }
    if (field === "password") {
      if (control.hasError("maxlength") || control.hasError("passwordSize"))
        return "This password is too long. Shorten it or use fewer special characters.";
      if (control.hasError("minlength"))
        return "Use at least 12 characters for your password.";
      if (control.hasError("letter") || control.hasError("number"))
        return "Include at least one letter and one number.";
    }
    if (field === "confirmPassword" && this.form.hasError("passwordMismatch"))
      return "Your passwords do not match.";
    return "";
  }
  private focusFirstError(): void {
    const field = fields.find((item) => this.fieldMessage(item));
    if (!field) return;
    // Wait for Angular to re-enable the fieldset after an API response.
    afterNextRender(
      () => {
        this.formElement?.nativeElement
          .querySelector<HTMLInputElement>(`input[name="${field}"]`)
          ?.focus();
      },
      { injector: this.injector },
    );
  }
  private showError(error: unknown): void {
    this.errorMessage = "Something went wrong. Please try again.";
    if (!(error instanceof HttpErrorResponse)) return;
    const detail = error.error?.detail;
    if (error.status === 0 || error.status === 504) {
      this.errorMessage =
        "SpotterX could not be reached. Check your connection and try again.";
    } else if (error.status === 401) {
      this.errorMessage = this.adminPortal
        ? "The email or password is incorrect for the administrator portal. Check your details and try again."
        : `The email or password is incorrect for the ${this.portalLabel.toLowerCase()} portal. Check your details and selected role.`;
    } else if (error.status === 409 && this.registerMode) {
      this.serverErrors.email = "An account with this email already exists.";
      this.errorMessage =
        "Sign in to your existing account or use another email address.";
    } else if (error.status === 429) {
      const seconds = Number(error.headers.get("Retry-After"));
      const minutes = Math.ceil(seconds / 60);
      this.errorMessage =
        Number.isFinite(minutes) && minutes > 0
          ? `Too many attempts. Please try again in ${minutes} minute${minutes === 1 ? "" : "s"}.`
          : "Too many attempts. Please wait before trying again.";
    } else if (error.status >= 500) {
      this.errorMessage =
        "SpotterX is temporarily unavailable. Please try again shortly.";
    } else if (Array.isArray(detail)) {
      for (const issue of detail) {
        const field = issue.loc?.at(-1) as AuthField;
        if (!fields.includes(field)) continue;
        this.serverErrors[field] =
          field === "email"
            ? "Enter a valid email address, such as you@example.com."
            : typeof issue.msg === "string"
              ? issue.msg.replace(/^Value error, /, "")
              : "Check this field and try again.";
      }
      this.errorMessage = "Check the highlighted fields and try again.";
    } else if (typeof detail === "string") {
      this.errorMessage = detail;
    } else if (typeof detail?.message === "string") {
      this.errorMessage = detail.message;
    }
    this.focusFirstError();
  }
  submit(): void {
    if (
      this.busy ||
      (!this.adminPortal && !this.role) ||
      (this.registerMode && this.role !== "owner")
    ) {
      return;
    }
    this.normalize("name");
    this.normalize("email");
    this.submitted = true;
    this.errorMessage = "";
    this.serverErrors = {};
    this.form.markAllAsTouched();
    if (this.form.invalid) {
      this.errorMessage = "Check the highlighted fields and try again.";
      this.focusFirstError();
      return;
    }
    this.busy = true;
    const { name, email, password } = this.form.getRawValue();
    const request = this.registerMode
      ? this.auth.register(name, email, password)
      : this.auth.login(
          this.adminPortal && email.toLowerCase() === "admin"
            ? "admin@spotterx.com"
            : email,
          password,
          this.adminPortal,
          this.role || undefined,
        );
    request.subscribe({
      next: (result) => {
        this.changeDetector.markForCheck();
        this.busy = false;
        if (this.registerMode)
          this.ui.success(
            "Your owner account is ready. Register your gym next.",
          );
        this.router.navigate([this.auth.homeFor(result.user)]);
      },
      error: (error) => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.showError(error);
      },
    });
  }
}
