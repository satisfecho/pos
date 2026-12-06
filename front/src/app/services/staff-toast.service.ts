import { Injectable, inject, signal } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

export type StaffToastType = 'success' | 'error' | 'info';

export interface StaffToast {
  message: string;
  type: StaffToastType;
}

const DEFAULT_DISMISS_MS = 3500;
/** Cap toast copy so API dumps never blow up the corner chip (#563). */
const MAX_MESSAGE_CHARS = 160;

/**
 * Global staff toast (replace-in-place). Host lives on `app-sidebar`.
 * Prefer this over per-page `.toast` CSS for transient success/error feedback.
 */
@Injectable({ providedIn: 'root' })
export class StaffToastService {
  private readonly translate = inject(TranslateService);
  readonly toast = signal<StaffToast | null>(null);
  private timeoutId?: ReturnType<typeof setTimeout>;

  show(message: string, type: StaffToastType = 'info', dismissMs = DEFAULT_DISMISS_MS): void {
    const cleaned = this.sanitizeMessage(message);
    if (!cleaned) return;
    this.clearTimer();
    this.toast.set({ message: cleaned, type });
    this.timeoutId = setTimeout(() => this.dismiss(), dismissMs);
  }

  success(message: string, dismissMs = DEFAULT_DISMISS_MS): void {
    this.show(message, 'success', dismissMs);
  }

  error(message: string, dismissMs = DEFAULT_DISMISS_MS): void {
    this.show(message, 'error', dismissMs);
  }

  info(message: string, dismissMs = DEFAULT_DISMISS_MS): void {
    this.show(message, 'info', dismissMs);
  }

  dismiss(): void {
    this.clearTimer();
    this.toast.set(null);
  }

  private clearTimer(): void {
    if (this.timeoutId) {
      clearTimeout(this.timeoutId);
      this.timeoutId = undefined;
    }
  }

  private sanitizeMessage(raw: string): string {
    const trimmed = (raw || '').trim().replace(/\s+/g, ' ');
    if (!trimmed) return '';
    // Reject obvious JSON / structured dumps in the corner toast.
    if (trimmed.startsWith('{') || trimmed.startsWith('[')) {
      return this.translate.instant('COMMON.ERROR');
    }
    if (trimmed.length <= MAX_MESSAGE_CHARS) return trimmed;
    return trimmed.slice(0, MAX_MESSAGE_CHARS - 1).trimEnd() + '…';
  }
}
