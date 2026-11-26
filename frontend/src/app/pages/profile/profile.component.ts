import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { errorMessage, UiService } from '../../core/ui.service';
import { User } from '../../models/models';

@Component({
  imports: [FormsModule],
  selector: 'app-profile',
  templateUrl: './profile.component.html',
  styleUrl: './profile.component.scss',
})
export class ProfileComponent {
  private readonly auth = inject(AuthService);
  private readonly api = inject(ApiService);
  private readonly ui = inject(UiService);
  protected readonly email = this.auth.user?.email ?? '';
  protected readonly saving = signal(false);
  protected readonly error = signal('');
  protected readonly form = {
    name: this.auth.user?.name ?? '',
    phone: this.auth.user?.phone ?? '',
  };

  protected save(): void {
    if (this.saving()) return;
    this.saving.set(true);
    this.error.set('');
    this.api.patch<User>('/users/me', this.form).subscribe({
      next: (user) => {
        this.auth.updateUser(user);
        this.form.name = user.name;
        this.form.phone = user.phone;
        this.saving.set(false);
        this.ui.success('Profile saved.');
      },
      error: (error: unknown) => {
        this.error.set(errorMessage(error));
        this.saving.set(false);
      },
    });
  }
}
