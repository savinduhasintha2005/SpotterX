import {
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { AlertCircleIcon, CheckIcon } from '@hugeicons/core-free-icons';
import { Observable, firstValueFrom, isObservable } from 'rxjs';
import { HugeiconComponent } from './hugeicon.component';

export type FoldSendState = 'idle' | 'folding' | 'flying' | 'success' | 'error';

export type FoldSendHandler = () => Promise<unknown> | Observable<unknown> | void;

@Component({
  selector: 'app-fold-send',
  standalone: true,
  imports: [HugeiconComponent],
  templateUrl: './fold-send.component.html',
  styleUrl: './fold-send.component.scss',
})
export class FoldSendComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly onSend = input<FoldSendHandler | null>(null);
  readonly onError = input<((error: unknown) => void) | null>(null);

  readonly label = input('Send message');
  readonly pendingLabel = input('Sending');
  readonly successLabel = input('Sent');
  readonly retryLabel = input('Try again');

  readonly background = input('#b4f52b');
  readonly color = input('#111a05');
  readonly successColor = input('#b4f52b');
  readonly errorColor = input('#ee8383');

  readonly width = input<number | string>(166);
  readonly height = input(50);
  readonly radius = input(15);
  readonly foldDuration = input(480);
  readonly flightDuration = input(570);
  readonly resetDelay = input(1700);
  readonly disabled = input(false);

  readonly sendSuccess = output<void>();
  readonly sendError = output<unknown>();

  protected readonly checkIcon = CheckIcon;
  protected readonly alertIcon = AlertCircleIcon;

  protected readonly state = signal<FoldSendState>('idle');

  private resetTimer?: ReturnType<typeof setTimeout>;
  private destroyed = false;

  protected readonly resolvedWidth = computed(() => {
    const w = this.width();
    return typeof w === 'number' ? `${w}px` : w;
  });

  protected readonly isBusy = computed(() => {
    const s = this.state();
    return s === 'folding' || s === 'flying';
  });

  protected readonly isInteractiveDisabled = computed(() => {
    const s = this.state();
    if (s === 'folding' || s === 'flying' || s === 'success') {
      return true;
    }
    return this.disabled();
  });

  protected readonly activeLabel = computed(() => {
    switch (this.state()) {
      case 'folding':
      case 'flying':
        return this.pendingLabel();
      case 'success':
        return this.successLabel();
      case 'error':
        return this.retryLabel();
      default:
        return this.label();
    }
  });

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.destroyed = true;
      if (this.resetTimer) {
        clearTimeout(this.resetTimer);
      }
    });
  }

  public async trigger(): Promise<void> {
    if (this.isInteractiveDisabled()) {
      return;
    }

    if (this.resetTimer) {
      clearTimeout(this.resetTimer);
      this.resetTimer = undefined;
    }

    const handler = this.onSend();
    if (!handler) {
      return;
    }

    this.state.set('folding');

    const foldWait = this.delay(this.foldDuration());
    const sendPromise = this.invokeHandler(handler);

    try {
      await Promise.all([foldWait, sendPromise]);
      if (this.destroyed) {
        return;
      }

      this.state.set('flying');
      await this.delay(this.flightDuration());
      if (this.destroyed) {
        return;
      }

      this.state.set('success');
      this.sendSuccess.emit();

      this.resetTimer = setTimeout(() => {
        if (!this.destroyed) {
          this.state.set('idle');
        }
      }, this.resetDelay());
    } catch (error) {
      if (this.destroyed) {
        return;
      }
      this.state.set('error');
      this.onError()?.(error);
      this.sendError.emit(error);
    }
  }

  private async invokeHandler(handler: FoldSendHandler): Promise<unknown> {
    const result = handler();
    if (isObservable(result)) {
      return firstValueFrom(result);
    }
    return Promise.resolve(result);
  }

  private delay(ms: number): Promise<void> {
    const clamped = Math.max(0, ms);
    if (clamped === 0) {
      return Promise.resolve();
    }
    return new Promise((resolve) => setTimeout(resolve, clamped));
  }
}
