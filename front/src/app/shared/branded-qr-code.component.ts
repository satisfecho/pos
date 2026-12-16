import { ChangeDetectionStrategy, Component, Input, computed, signal } from '@angular/core';
import { QRCodeComponent } from 'angularx-qrcode';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';

/** Satisfecho mark drawn in the QR centre (white pad + orange hollow squares). */
export const SATISFECHO_QR_LOGO_SRC = '/satisfecho-qr-logo.svg';

/**
 * Guest/staff QR with Satisfecho centre logo and a vertical
 * "powered by satisfecho.de" label tight to the code.
 */
@Component({
  selector: 'app-branded-qr-code',
  standalone: true,
  imports: [QRCodeComponent, TranslatePipe, TranslateDirective],
  template: `
    <div
      class="branded-qr"
      [class.branded-qr--compact]="compact()"
      data-testid="branded-qr"
    >
      <div class="branded-qr__code">
        <qrcode
          [qrdata]="qrdata"
          [width]="width"
          [margin]="margin"
          [errorCorrectionLevel]="'H'"
          elementType="canvas"
          [imageSrc]="logoSrc"
          [imageWidth]="logoPx()"
          [imageHeight]="logoPx()"
          [cssClass]="cssClass"
          [alt]="alt"
          [ariaLabel]="ariaLabel"
          [title]="title"
        ></qrcode>
      </div>
      <span class="branded-qr__powered" data-testid="branded-qr-powered">
        {{ 'COMMON.POWERED_BY_SATISFECHO' | translate }}
      </span>
    </div>
  `,
  styles: `
    :host {
      display: inline-flex;
      line-height: 0;
    }

    .branded-qr {
      display: inline-flex;
      flex-direction: row;
      align-items: stretch;
      gap: 0.2rem;
      max-width: 100%;
    }

    .branded-qr__code {
      flex: 0 0 auto;
      line-height: 0;
    }

    .branded-qr__code ::ng-deep canvas,
    .branded-qr__code ::ng-deep img {
      display: block;
      max-width: 100%;
      height: auto;
    }

    .branded-qr__powered {
      flex: 0 0 auto;
      align-self: stretch;
      display: flex;
      align-items: center;
      justify-content: center;
      writing-mode: vertical-rl;
      transform: rotate(180deg);
      font-size: 0.5625rem;
      font-weight: 500;
      letter-spacing: 0.06em;
      line-height: 1.1;
      color: #555;
      text-transform: lowercase;
      white-space: nowrap;
      user-select: none;
      padding: 0.15rem 0;
    }

    .branded-qr--compact .branded-qr__powered {
      font-size: 0.5rem;
      letter-spacing: 0.04em;
      gap: 0.12rem;
    }

    @media print {
      .branded-qr__powered {
        color: #000;
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BrandedQrCodeComponent {
  /** Payload URL / text encoded in the QR. */
  @Input({ required: true }) qrdata = '';

  /** Pixel width of the QR canvas. */
  @Input() set width(value: number) {
    const n = Number(value);
    this.widthSignal.set(Number.isFinite(n) && n > 0 ? n : 180);
  }
  get width(): number {
    return this.widthSignal();
  }

  /** Quiet-zone modules (angularx-qrcode margin). */
  @Input() margin = 1;

  /** Optional class on the inner qrcode host. */
  @Input() cssClass = 'branded-qr-code';

  @Input() alt?: string;
  @Input() ariaLabel?: string;
  @Input() title?: string;

  /** Override centre logo; defaults to Satisfecho mark. */
  @Input() logoSrc = SATISFECHO_QR_LOGO_SRC;

  private readonly widthSignal = signal(180);

  readonly compact = computed(() => this.widthSignal() <= 120);

  /** Centre logo ~20% of QR width; stays scannable with level H. */
  readonly logoPx = computed(() => {
    const w = this.widthSignal();
    return Math.max(22, Math.round(w * 0.2));
  });
}
