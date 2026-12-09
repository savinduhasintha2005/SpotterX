import { ChangeDetectorRef, Component, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { ActivatedRoute, Router, RouterLink } from "@angular/router";
import { ApiService } from "../../core/api.service";
import { AuthService } from "../../core/auth.service";
import { UiService } from "../../core/ui.service";
import { PlatformPlan } from "../../models/platform.models";
import { IconComponent } from "../../shared/icon.component";

@Component({
  selector: "app-onboarding",
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, IconComponent],
  templateUrl: "./onboarding.component.html",
  styleUrl: "./onboarding.component.scss",
})
export class OnboardingComponent implements OnInit {
  plans: PlatformPlan[] = [];
  busy = false;
  loading = true;
  consent = false;
  newBranch = false;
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
    this.gym.business_email = this.auth.user?.email || "";
    this.api.get<PlatformPlan[]>("/platform/plans").subscribe({
      next: (plans) => {
        this.changeDetector.markForCheck();
        this.plans = plans;
        this.gym.platform_plan_id = plans[0]?.id || 0;
        this.loading = false;
      },
      error: (error) => {
        this.changeDetector.markForCheck();
        this.loading = false;
        this.ui.error(error);
      },
    });
  }
  save(): void {
    if (this.busy || !this.consent) {
      return;
    }
    this.busy = true;
    this.api
      .post(this.newBranch ? "/gyms/branches" : "/gyms", this.gym)
      .subscribe({
        next: () =>
          this.auth.loadUser().subscribe({
            next: () => {
              this.ui.success(
                this.newBranch
                  ? "Your new branch has been submitted for review."
                  : "Your gym registration has been submitted for review.",
              );
              this.router.navigate([
                this.newBranch ? "/branches" : "/subscription",
              ]);
            },
            error: (error) => {
              this.changeDetector.markForCheck();
              this.busy = false;
              this.ui.error(error);
            },
          }),
        error: (error) => {
          this.changeDetector.markForCheck();
          this.busy = false;
          this.ui.error(error);
        },
      });
  }
}
