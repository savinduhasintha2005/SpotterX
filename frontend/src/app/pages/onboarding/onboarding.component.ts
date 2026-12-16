import { ChangeDetectorRef, Component, DestroyRef, OnInit, inject } from "@angular/core";
import { takeUntilDestroyed } from "@angular/core/rxjs-interop";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { ActivatedRoute, Router, RouterLink } from "@angular/router";
import { ApiService } from "../../core/api.service";
import { AuthService } from "../../core/auth.service";
import { UiService } from "../../core/ui.service";
import { GymDetail, PlatformPlan } from "../../models/platform.models";
import { forkJoin, of, switchMap } from "rxjs";
import { IconComponent } from "../../shared/icon.component";
import { PixelCardComponent } from "../../shared/pixel-card.component";

@Component({
  selector: "app-onboarding",
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, IconComponent, PixelCardComponent],
  templateUrl: "./onboarding.component.html",
  styleUrl: "./onboarding.component.scss",
})
export class OnboardingComponent implements OnInit {
  private readonly destroyRef = inject(DestroyRef);
  plans: PlatformPlan[] = [];
  readonly planPixelColors = ["#b4f52b", "#8cd8b6", "#5f8d32"];
  busy = false;
  loading = true;
  consent = false;
  newBranch = false;
  editApplication = false;
  failed = false;
  gym = {
    name: "",
    address: "",
    contact_phone: "",
    description: "",
    platform_plan_id: 0,
    legal_name: "",
    registration_number: "",
    business_email: "",
    city: "",
    country: "LK",
    website: "",
    owner_statement: "",
  };
  constructor(
    private changeDetector: ChangeDetectorRef,
    private api: ApiService,
    public auth: AuthService,
    private router: Router,
    private ui: UiService,
    private route: ActivatedRoute,
  ) {}
  ngOnInit(): void {
    this.newBranch = this.route.snapshot.data["newBranch"] === true;
    this.editApplication = this.route.snapshot.data["editApplication"] === true;
    this.gym.business_email = this.auth.user?.email || "";
    this.loadPlans();
  }

  loadPlans(): void {
    this.failed = false;
    this.loading = true;
    forkJoin({
      plans: this.api.get<PlatformPlan[]>("/platform/plans"),
      detail: this.editApplication ? this.api.get<GymDetail>("/platform/me") : of(null),
    }).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: ({ plans, detail }) => {
        this.changeDetector.markForCheck();
        this.plans = plans;
        this.gym.platform_plan_id = plans[0]?.id || 0;
        if (detail) {
          const { gym, application } = detail;
          this.gym = {
            name: gym.name,
            address: gym.address,
            contact_phone: gym.contact_phone,
            description: gym.description,
            platform_plan_id: plans.some((plan) => plan.id === application.requested_plan_id)
              ? application.requested_plan_id
              : this.gym.platform_plan_id,
            legal_name: application.legal_name,
            registration_number: application.registration_number,
            business_email: application.business_email,
            city: application.city,
            country: application.country,
            website: application.website,
            owner_statement: application.owner_statement,
          };
        }
        this.loading = false;
      },
      error: (error) => {
        this.changeDetector.markForCheck();
        this.loading = false;
        this.failed = true;
        this.ui.error(error);
      },
    });
  }
  save(): void {
    if (this.busy || !this.consent) {
      return;
    }
    this.busy = true;
    const request = this.editApplication
      ? this.api.patch("/platform/application", this.gym)
      : this.api.post(this.newBranch ? "/gyms/branches" : "/gyms", this.gym);
    request.pipe(
      switchMap(() => this.auth.loadUser()),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: () => {
        this.ui.success(
          this.newBranch
            ? "Your new branch has been submitted for review."
            : this.editApplication
              ? "Your application has been resubmitted for review."
              : "Your gym registration has been submitted for review.",
        );
        void this.router.navigate([this.newBranch ? "/branches" : "/subscription"]);
      },
      error: (error: unknown) => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.ui.error(error);
      },
    });
  }
}
