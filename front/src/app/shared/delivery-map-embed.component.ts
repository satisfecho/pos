import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
} from '@angular/core';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';

/** One map pin for staff/courier delivery maps (OpenStreetMap embed; no API key). */
export interface DeliveryMapPoint {
  lat: number;
  lon: number;
  label?: string | null;
}

/**
 * Staff/courier-only map embed via OpenStreetMap (no paid keys).
 * Prefer drop-off marker when present; otherwise restaurant/pickup.
 */
@Component({
  selector: 'app-delivery-map-embed',
  standalone: true,
  imports: [TranslatePipe, TranslateDirective],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (embedUrl()) {
      <div class="delivery-map" data-testid="delivery-map-embed">
        <iframe
          class="delivery-map-frame"
          [src]="embedUrl()!"
          [title]="'DELIVERY_MAP.TITLE' | translate"
          loading="lazy"
          referrerpolicy="no-referrer-when-downgrade"
        ></iframe>
        <div class="delivery-map-links">
          @if (primaryOsmUrl()) {
            <a [href]="primaryOsmUrl()!" target="_blank" rel="noopener noreferrer">
              {{ 'DELIVERY_MAP.OPEN_OSM' | translate }}
            </a>
          }
          @if (secondaryOsmUrl()) {
            <a [href]="secondaryOsmUrl()!" target="_blank" rel="noopener noreferrer">
              {{ secondaryLinkLabelKey() | translate }}
            </a>
          }
        </div>
      </div>
    }
  `,
  styles: [
    `
      .delivery-map {
        margin-top: var(--space-3);
        border: 1px solid var(--color-border);
        border-radius: var(--radius-md);
        overflow: hidden;
        background: var(--color-surface);
      }
      .delivery-map-frame {
        display: block;
        width: 100%;
        height: 220px;
        border: 0;
      }
      .delivery-map-links {
        display: flex;
        flex-wrap: wrap;
        gap: var(--space-3);
        padding: var(--space-2) var(--space-3);
        font-size: 0.875rem;
      }
      .delivery-map-links a {
        color: var(--color-primary);
      }
    `,
  ],
})
export class DeliveryMapEmbedComponent {
  private sanitizer = inject(DomSanitizer);

  /** Drop-off / delivery pin (preferred). */
  delivery = input<DeliveryMapPoint | null>(null);
  /** Restaurant / pickup pin. */
  pickup = input<DeliveryMapPoint | null>(null);

  private primary = computed(() => {
    const d = this.normalized(this.delivery());
    if (d) return { point: d, kind: 'delivery' as const };
    const p = this.normalized(this.pickup());
    if (p) return { point: p, kind: 'pickup' as const };
    return null;
  });

  private secondary = computed(() => {
    const prim = this.primary();
    if (!prim) return null;
    if (prim.kind === 'delivery') {
      return this.normalized(this.pickup());
    }
    return this.normalized(this.delivery());
  });

  embedUrl = computed((): SafeResourceUrl | null => {
    const prim = this.primary();
    if (!prim) return null;
    const { lat, lon } = prim.point;
    const delta = 0.012;
    const bbox = `${lon - delta},${lat - delta},${lon + delta},${lat + delta}`;
    const raw =
      `https://www.openstreetmap.org/export/embed.html?bbox=${encodeURIComponent(bbox)}` +
      `&layer=mapnik&marker=${encodeURIComponent(`${lat},${lon}`)}`;
    return this.sanitizer.bypassSecurityTrustResourceUrl(raw);
  });

  primaryOsmUrl = computed(() => {
    const prim = this.primary();
    if (!prim) return null;
    return this.osmMarkerUrl(prim.point.lat, prim.point.lon);
  });

  secondaryOsmUrl = computed(() => {
    const sec = this.secondary();
    if (!sec) return null;
    return this.osmMarkerUrl(sec.lat, sec.lon);
  });

  secondaryLinkLabelKey = computed(() => {
    const prim = this.primary();
    if (prim?.kind === 'delivery') {
      return 'DELIVERY_MAP.OPEN_PICKUP';
    }
    return 'DELIVERY_MAP.OPEN_DROPOFF';
  });

  private normalized(p: DeliveryMapPoint | null | undefined): DeliveryMapPoint | null {
    if (!p) return null;
    const lat = Number(p.lat);
    const lon = Number(p.lon);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
    if (lat < -90 || lat > 90 || lon < -180 || lon > 180) return null;
    return { lat, lon, label: p.label };
  }

  private osmMarkerUrl(lat: number, lon: number): string {
    return `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=16/${lat}/${lon}`;
  }
}
