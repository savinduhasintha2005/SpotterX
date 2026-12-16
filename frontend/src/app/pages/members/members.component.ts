import { AvatarComponent } from "../../shared/avatar.component";
import { ChangeDetectorRef, Component, OnDestroy, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { ActivatedRoute, RouterLink } from "@angular/router";
import { forkJoin, of, Subject, Subscription, debounceTime } from "rxjs";
import { ApiService } from "../../core/api.service";
import { AuthService } from "../../core/auth.service";
import { UiService, initials, localDate } from "../../core/ui.service";
import { Coach, Member, MembershipPlan, PageResult } from "../../models/models";
import { IconComponent } from "../../shared/icon.component";

@Component({
  selector: "app-members",
  standalone: true,
  imports: [
    AvatarComponent,
    RouterLink,
    CommonModule,
    FormsModule,
    IconComponent,
  ],
  templateUrl: "./members.component.html",
  styleUrl: "./members.component.scss",
})
export class MembersComponent implements OnInit, OnDestroy {
  members: Member[] = [];
  coaches: Pick<Coach, "id" | "name" | "is_active">[] = [];
  plans: MembershipPlan[] = [];
  selected: Member | null = null;
  search = "";
  filter = "all";
  loading = true;
  saving = false;
  optionsLoading = true;
  showForm = false;
  editingId: number | null = null;
  total = 0;
  offset = 0;
  initials = initials;
  form = this.emptyForm();
  private searchChanges = new Subject<void>();
  private searchSubscription?: Subscription;
  private request?: Subscription;

  constructor(
    private changeDetector: ChangeDetectorRef,
    private api: ApiService,
    public auth: AuthService,
    private ui: UiService,
    private route: ActivatedRoute,
  ) {}

  ngOnInit(): void {
    this.searchSubscription = this.searchChanges
      .pipe(debounceTime(250))
      .subscribe(() => {
        this.offset = 0;
        this.load();
      });
    this.load();
    if (this.auth.user?.role === "owner" || this.auth.user?.role === "coach") {
      forkJoin({
        coaches:
          this.auth.user.role === "owner"
            ? this.api.all<Coach>("/coaches")
            : of([this.auth.user]),
        plans: this.api.get<MembershipPlan[]>("/members/membership-options"),
      }).subscribe({
        next: (data) => {
          this.changeDetector.markForCheck();
          this.coaches = data.coaches;
          this.plans = data.plans;
          this.optionsLoading = false;
          if (this.route.snapshot.queryParamMap.get("add") === "true") {
            this.openAdd();
          }
        },
        error: (error) => {
          this.changeDetector.markForCheck();
          this.optionsLoading = false;
          this.ui.error(error);
        },
      });
    }
  }

  emptyForm() {
    return {
      name: "",
      email: "",
      password: "",
      phone: "",
      age: 25,
      height_cm: 170,
      weight_kg: 70,
      target_weight_kg: 65,
      fitness_goal: "Build muscle",
      coach_id: 0,
      membership_plan_id: 0,
      renewal_date: localDate(),
      is_active: true,
    };
  }

  load(): void {
    this.request?.unsubscribe();
    this.loading = true;
    const directory = this.auth.user?.role === "coach" ? "/coaches/me/members" : "/members";
    this.request = this.api
      .get<PageResult<Member>>(
        `${directory}?limit=100&offset=${this.offset}&search=${encodeURIComponent(this.search)}&status=${this.filter}`,
      )
      .subscribe({
        next: (result) => {
          this.changeDetector.markForCheck();
          this.members = result.items;
          this.total = result.total;
          const requestedId = Number(
            this.route.snapshot.queryParamMap.get("member"),
          );
          const previousId = this.selected?.id || requestedId;
          this.selected =
            this.members.find((member) => member.id === previousId) ||
            this.members[0] ||
            null;
          if (
            requestedId &&
            !this.members.some((member) => member.id === requestedId)
          ) {
            this.api.get<Member>("/members/" + requestedId).subscribe({
              next: (member) => {
                this.selected = member;
                this.changeDetector.markForCheck();
              },
              error: (error) => this.ui.error(error),
            });
          }
          this.loading = false;
        },
        error: (error) => {
          this.changeDetector.markForCheck();
          this.loading = false;
          this.ui.error(error);
        },
      });
  }

  get filteredMembers(): Member[] {
    return this.members;
  }
  searchChanged(): void {
    this.searchChanges.next();
  }
  setFilter(filter: string): void {
    this.filter = filter;
    this.offset = 0;
    this.load();
  }
  get availableCoaches(): Pick<Coach, "id" | "name" | "is_active">[] {
    return this.coaches.filter(
      (coach) =>
        coach.is_active ||
        (this.editingId !== null && coach.id === this.form.coach_id),
    );
  }

  openAdd(): void {
    if (
      !this.coaches.some((coach) => coach.is_active) ||
      !this.plans.some((plan) => plan.is_active)
    ) {
      this.ui.show(
        this.auth.user?.role === "coach"
          ? "Ask your gym owner to add an active membership plan before creating a member."
          : "Add an active coach and a membership plan before adding your first member.",
        "error",
      );
      return;
    }
    this.editingId = null;
    this.form = this.emptyForm();
    this.form.coach_id = this.coaches.find((coach) => coach.is_active)!.id;
    this.form.membership_plan_id = this.plans.find(
      (plan) => plan.is_active,
    )!.id;
    this.showForm = true;
  }

  get availablePlans(): MembershipPlan[] {
    return this.plans.filter(
      (plan) =>
        plan.is_active ||
        (this.editingId !== null &&
          plan.id === this.selected?.membership_plan_id),
    );
  }

  openEdit(): void {
    if (!this.selected) {
      return;
    }
    const m = this.selected;
    this.editingId = m.id;
    this.form = {
      name: m.name,
      email: m.email,
      password: "",
      phone: m.phone,
      age: m.age,
      height_cm: m.height_cm,
      weight_kg: m.weight_kg,
      target_weight_kg: m.target_weight_kg,
      fitness_goal: m.fitness_goal,
      coach_id: m.coach_id,
      membership_plan_id: m.membership_plan_id,
      renewal_date: m.renewal_date,
      is_active: m.is_active,
    };
    this.showForm = true;
  }

  save(): void {
    if (this.saving) {
      return;
    }
    this.saving = true;
    const { email, password, is_active, ...details } = this.form;
    const request = this.editingId
      ? this.api.patch<Member>("/members/" + this.editingId, {
          ...details,
          is_active: is_active,
        })
      : this.api.post<Member>("/members", {
          ...details,
          email: email,
          password: password,
        });
    request.subscribe({
      next: (member) => {
        this.changeDetector.markForCheck();
        this.saving = false;
        this.showForm = false;
        this.selected = member;
        this.ui.success(
          this.editingId
            ? "Member details updated."
            : "Your new member is ready to get stronger.",
        );
        this.load();
      },
      error: (error) => {
        this.changeDetector.markForCheck();
        this.saving = false;
        this.ui.error(error);
      },
    });
  }

  changePage(direction: number): void {
    this.offset = Math.max(0, this.offset + direction * 100);
    this.load();
  }
  ngOnDestroy(): void {
    this.request?.unsubscribe();
    this.searchSubscription?.unsubscribe();
  }
}
