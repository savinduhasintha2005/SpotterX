import { ChangeDetectorRef, Component, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { Router, RouterLink } from "@angular/router";
import { ApiService } from "../../core/api.service";
import { AuthService } from "../../core/auth.service";
import { UiService } from "../../core/ui.service";
import { Branch, PageResult, User } from "../../models/models";
import { BranchSummaryComponent } from "./branch-summary.component";
import { IconComponent } from "../../shared/icon.component";

@Component({
  selector: "app-branches",
  standalone: true,
  imports: [CommonModule, RouterLink, IconComponent, BranchSummaryComponent],
  templateUrl: "./branches.component.html",
  styleUrl: "./branches.component.scss",
})
export class BranchesComponent implements OnInit {
  branches: Branch[] = [];
  loading = true;
  failed = false;
  selecting: number | null = null;

  constructor(
    private changeDetector: ChangeDetectorRef,
    public auth: AuthService,
    private api: ApiService,
    private ui: UiService,
    private router: Router,
  ) {}

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading = true;
    this.failed = false;
    this.api.get<PageResult<Branch>>("/gyms/branches").subscribe({
      next: (result) => {
        this.changeDetector.markForCheck();
        this.branches = result.items;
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

  open(branch: Branch, destination: string): void {
    if (this.selecting !== null) return;
    this.selecting = branch.id;
    this.api
      .post<User>("/gyms/branches/" + branch.id + "/select", {})
      .subscribe({
        next: (user) => {
          this.auth.updateUser(user);
          this.selecting = null;
          this.router.navigateByUrl(
            user.can_access_gym ? destination : "/subscription",
          );
        },
        error: (error) => {
          this.changeDetector.markForCheck();
          this.selecting = null;
          this.ui.error(error);
        },
      });
  }
}
