import { Component, inject, signal } from '@angular/core';
import { AvatarComponent } from '../../shared/avatar.component';
import { InstallService } from '../../core/install.service';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { errorMessage, UiService } from '../../core/ui.service';
import { LoginResult, User } from '../../models/models';

@Component({
  imports: [FormsModule, AvatarComponent],
  selector: 'app-profile',
  templateUrl: './profile.component.html',
  styleUrl: './profile.component.scss',
})
export class ProfileComponent {
  private readonly auth = inject(AuthService);
  private readonly api = inject(ApiService);
  private readonly ui = inject(UiService);
  protected readonly install = inject(InstallService);
  protected readonly seed = this.auth.user?.avatar_seed ?? '';
  protected readonly styles = ['notionists', 'lorelei', 'adventurer', 'bottts'];
  protected readonly passwordError = signal('');
  protected readonly changing = signal(false);
  protected passwords = { current_password: '', password: '' };

  protected changePassword() {
    if (this.changing()) return;
    this.changing.set(true);
    this.passwordError.set('');
    this.api.post<LoginResult>('/auth/change-password', this.passwords).subscribe({
      next: (result) => {
        this.auth.saveLogin(result);
        this.passwords = { current_password: '', password: '' };
        this.changing.set(false);
        this.ui.success('Password changed. Other sessions have been signed out.');
      },
      error: (err) => {
        this.passwordError.set(errorMessage(err));
        this.changing.set(false);
      },
    });
  }
  protected readonly email = this.auth.user?.email ?? '';
  protected readonly saving = signal(false);
  protected readonly error = signal('');
  protected readonly form = {
    name: this.auth.user?.name ?? '',
    avatar_style: this.auth.user?.avatar_style ?? 'notionists',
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
