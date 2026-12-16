import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  input,
  OnDestroy,
  output,
  viewChild,
} from '@angular/core';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';

/**
 * Shared guest product detail overlay for public delivery + table QR menu.
 * Large hero image, optional description/ingredients, swipe / prev-next, close chrome.
 */
@Component({
  selector: 'app-public-product-detail-sheet',
  standalone: true,
  imports: [TranslatePipe, TranslateDirective],
  changeDetection: ChangeDetectionStrategy.Eager,
  templateUrl: './public-product-detail-sheet.component.html',
  styleUrl: './public-product-detail-sheet.component.scss',
})
export class PublicProductDetailSheetComponent implements OnDestroy {
  readonly productName = input.required<string>();
  readonly imageUrl = input<string | null>(null);
  readonly priceLabel = input.required<string>();
  readonly listPriceLabel = input<string | null>(null);
  readonly promoLabel = input<string | null>(null);
  readonly description = input<string | null>(null);
  readonly ingredients = input<string | null>(null);
  readonly stockLeft = input<number | null>(null);
  readonly addLabel = input.required<string>();
  readonly addDisabled = input(false);
  readonly showAdd = input(true);
  readonly canGoPrev = input(false);
  readonly canGoNext = input(false);

  readonly closed = output<void>();
  readonly prev = output<void>();
  readonly next = output<void>();
  readonly add = output<void>();

  private readonly closeBtn = viewChild<ElementRef<HTMLButtonElement>>('closeBtn');
  private touchStartX: number | null = null;
  private touchStartY: number | null = null;
  private readonly swipeThresholdPx = 56;
  private previousOverflow = '';

  constructor() {
    afterNextRender(() => {
      this.previousOverflow = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
      this.closeBtn()?.nativeElement.focus({ preventScroll: true });
    });
  }

  ngOnDestroy(): void {
    document.body.style.overflow = this.previousOverflow;
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    this.closed.emit();
  }

  @HostListener('document:keydown.arrowleft')
  onArrowLeft(): void {
    if (this.canGoPrev()) this.prev.emit();
  }

  @HostListener('document:keydown.arrowright')
  onArrowRight(): void {
    if (this.canGoNext()) this.next.emit();
  }

  onBackdropClick(): void {
    this.closed.emit();
  }

  onTouchStart(event: TouchEvent): void {
    const t = event.changedTouches[0];
    if (!t) return;
    this.touchStartX = t.clientX;
    this.touchStartY = t.clientY;
  }

  onTouchEnd(event: TouchEvent): void {
    if (this.touchStartX == null || this.touchStartY == null) return;
    const t = event.changedTouches[0];
    if (!t) return;
    const dx = t.clientX - this.touchStartX;
    const dy = t.clientY - this.touchStartY;
    this.touchStartX = null;
    this.touchStartY = null;
    if (Math.abs(dx) < this.swipeThresholdPx || Math.abs(dx) < Math.abs(dy)) return;
    if (dx < 0 && this.canGoNext()) {
      this.next.emit();
    } else if (dx > 0 && this.canGoPrev()) {
      this.prev.emit();
    }
  }
}
