import { ErrorHandler, Injectable, inject } from '@angular/core';
import { ApiService } from './api.service';

@Injectable()
export class ClientErrorReporter implements ErrorHandler {
  private api = inject(ApiService);
  private lastSentAt = 0;
  private lastMessage = '';

  handleError(error: unknown): void {
    console.error(error);
    const user = this.api.getCurrentUser();
    if (!user?.id) return;
    const message =
      error instanceof Error
        ? error.message
        : typeof error === 'string'
          ? error
          : 'Unknown client error';
    const stack = error instanceof Error ? (error.stack || '').slice(0, 2000) : undefined;
    const now = Date.now();
    if (message === this.lastMessage && now - this.lastSentAt < 5000) return;
    this.lastMessage = message;
    this.lastSentAt = now;
    const path = typeof location !== 'undefined' ? location.pathname : undefined;
    this.api
      .reportClientError({ message: message.slice(0, 500), source: 'angular', path, stack })
      .subscribe({ error: () => undefined });
  }
}
