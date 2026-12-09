import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  BehaviorSubject,
  catchError,
  combineLatest,
  distinctUntilChanged,
  forkJoin,
  map,
  of,
  switchMap,
} from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/ui.service';
import { Member, MemberOption } from '../../models/models';
import { ChartComponent } from '../../shared/chart.component';

interface Measurement {
  id: number;
  recorded_on: string;
  weight_kg: number;
  height_cm: number;
  bmi: number;
}

@Component({
  imports: [ChartComponent, RouterLink],
  selector: 'app-progress',
  styleUrl: './progress.component.scss',
  templateUrl: './progress.component.html',
})
export class ProgressComponent {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly auth = inject(AuthService);
  private readonly reload = new BehaviorSubject(0);
  protected readonly user = this.auth.user!;
  protected readonly members = signal<MemberOption[]>([]);
  protected readonly selected = signal(0);
  protected readonly records = signal<Measurement[]>([]);
  protected readonly points = computed(() =>
    this.records().map((r) => ({ label: r.recorded_on, value: r.weight_kg })),
  );
  protected readonly latest = computed(() => this.records().at(-1));
  protected readonly loading = signal(true);
  protected readonly error = signal('');

  constructor() {
    combineLatest([
      this.auth.userChanges.pipe(
        map((user) => user?.gym_id),
        distinctUntilChanged(),
      ),
      this.reload,
    ])
      .pipe(
        switchMap(() => {
          this.clear();
          this.members.set([]);
          const options =
            this.user.role === 'member' ? of([]) : this.api.all<MemberOption>('/members/options');
          return options.pipe(
            switchMap((members) => {
              this.members.set(members);
              return this.route.queryParamMap.pipe(
                switchMap((params) => this.history(members, params.get('member'))),
              );
            }),
            catchError((err) => this.failed(err)),
          );
        }),
        takeUntilDestroyed(),
      )
      .subscribe((rows) => {
        this.records.set(rows);
        this.loading.set(false);
      });
  }

  private clear() {
    this.error.set('');
    this.records.set([]);
    this.selected.set(0);
    this.loading.set(true);
  }

  private failed(err: unknown) {
    this.error.set(errorMessage(err));
    return of([]);
  }

  private history(members: MemberOption[], requested: string | null) {
    this.clear();
    const own = this.user.role === 'member';
    const id = requested === null ? (own ? this.user.id : members[0]?.id) : Number(requested);
    if (!id || !(own ? id === this.user.id : members.some((member) => member.id === id))) {
      if (requested !== null) this.error.set('This member is unavailable in your workspace.');
      return of([]);
    }
    this.selected.set(id);
    return forkJoin({
      rows: this.api.get<Measurement[]>('/progress/' + id),
      profile: this.api.get<Member>(own ? '/members/me' : '/members/' + id),
    }).pipe(
      map(({ rows, profile }) => {
        const last = rows.at(-1);
        if (
          last &&
          (last.weight_kg !== profile.weight_kg ||
            last.height_cm !== profile.height_cm ||
            last.bmi !== profile.bmi)
        ) {
          this.error.set(
            'Measurement history and the member profile differ. Retry to refresh both.',
          );
          return [];
        }
        return rows;
      }),
      catchError((err) => this.failed(err)),
    );
  }

  protected select(id: string) {
    void this.router.navigate([], { relativeTo: this.route, queryParams: { member: id } });
  }
  protected retry() {
    this.reload.next(this.reload.value + 1);
  }
}
