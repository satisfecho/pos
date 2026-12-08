/**
 * Central brand configuration for the India POS product.
 *
 * One typed source for identity, assets, palette, typography, URLs, legal
 * attribution, and feature flags. `BRAND_DEFAULTS` is the build-time default;
 * an operator can override it at runtime with `/brand.json` (see BrandService).
 *
 * The values below are a MARKED DEVELOPMENT PLACEHOLDER until UQ-01 (final
 * product name and palette) and UQ-02 (Devanagari font redistribution licence)
 * are answered. Do not add a logo or font binary without a verified licence.
 */

export type BrandStatus = 'development-placeholder' | 'configured';

export interface BrandFeatures {
  /** Marketing site, features, about, news, and the localised `/:lang` tree. */
  marketingSite: boolean;
  /** Public pricing page. */
  pricing: boolean;
  /** Self-serve restaurant signup. First-owner bootstrap stays available via the backend. */
  publicSignup: boolean;
  /** Platform operator portal (`/platform`). */
  platformPortal: boolean;
  /** SaaS subscription paywall. */
  saasBilling: boolean;
}

export interface BrandConfig {
  status: BrandStatus;
  productName: string;
  shortName: string;
  tagline: string;
  supportEmail: string;
  supportUrl: string;
  websiteUrl: string;
  sourceCodeUrl: string;
  logo: { light: string; dark: string; mark: string };
  favicon: string;
  palette: { primary: string; primaryHover?: string; accent?: string; onPrimary: string };
  typography: { latin: string; devanagari: string };
  legal: { entity: string; jurisdiction: string; license: string };
  features: BrandFeatures;
}

export const BRAND_CONFIG_URL = '/brand.json';

const SYSTEM_SANS =
  "system-ui, -apple-system, 'Segoe UI', Roboto, 'Noto Sans', 'Helvetica Neue', Arial, sans-serif";
const SYSTEM_DEVANAGARI =
  "'Nirmala UI', Mangal, 'Noto Sans Devanagari', 'Kohinoor Devanagari', system-ui, sans-serif";

export const BRAND_DEFAULTS: BrandConfig = {
  status: 'development-placeholder',
  productName: 'India POS',
  shortName: 'POS',
  tagline: 'Restaurant point of sale for India',
  supportEmail: '',
  supportUrl: '',
  websiteUrl: '',
  sourceCodeUrl: 'https://github.com/satisfecho/pos',
  logo: {
    light: '/brand/mark.svg',
    dark: '/brand/mark.svg',
    mark: '/brand/mark.svg',
  },
  favicon: '/favicon-india.svg',
  palette: {
    primary: '#D35233',
    onPrimary: '#ffffff',
  },
  typography: {
    latin: SYSTEM_SANS,
    devanagari: SYSTEM_DEVANAGARI,
  },
  legal: {
    entity: 'India POS (development placeholder)',
    jurisdiction: 'India',
    license: 'AGPL-3.0',
  },
  features: {
    marketingSite: false,
    pricing: false,
    publicSignup: false,
    platformPortal: false,
    saasBilling: false,
  },
};

const HEX_COLOR = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;
const SAFE_URL = /^(?:\/[A-Za-z0-9._~!$&'()*+,;=:@%/-]*|https?:\/\/[^\s<>"']+|mailto:[^\s<>"']+)$/;
const SAFE_EMAIL = /^$|^[^\s<>@]+@[^\s<>@]+\.[^\s<>@]+$/;
const SAFE_TEXT = /^[^\u0000-\u001f<>]*$/;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function readString(
  source: Record<string, unknown>,
  key: string,
  fallback: string,
  pattern: RegExp,
): string {
  const value = source[key];
  if (value === undefined) return fallback;
  if (typeof value !== 'string' || !pattern.test(value)) {
    throw new Error(`Invalid brand field: ${key}`);
  }
  return value;
}

function readBoolean(source: Record<string, unknown>, key: string, fallback: boolean): boolean {
  const value = source[key];
  if (value === undefined) return fallback;
  if (typeof value !== 'boolean') throw new Error(`Invalid brand field: ${key}`);
  return value;
}

function readGroup(source: Record<string, unknown>, key: string): Record<string, unknown> {
  const value = source[key];
  if (value === undefined) return {};
  if (!isRecord(value)) throw new Error(`Invalid brand group: ${key}`);
  return value;
}

/**
 * Merge a runtime `/brand.json` payload over the build defaults.
 * Returns null when any supplied field is invalid, so the caller keeps the
 * defaults instead of applying a half-valid identity.
 */
export function mergeBrandConfig(raw: unknown): BrandConfig | null {
  if (!isRecord(raw)) return null;
  try {
    const logo = readGroup(raw, 'logo');
    const palette = readGroup(raw, 'palette');
    const typography = readGroup(raw, 'typography');
    const legal = readGroup(raw, 'legal');
    const features = readGroup(raw, 'features');

    const statusValue = raw['status'];
    const status: BrandStatus =
      statusValue === undefined
        ? BRAND_DEFAULTS.status
        : statusValue === 'configured' || statusValue === 'development-placeholder'
          ? statusValue
          : (() => {
              throw new Error('Invalid brand field: status');
            })();

    return {
      status,
      productName: readString(raw, 'productName', BRAND_DEFAULTS.productName, SAFE_TEXT),
      shortName: readString(raw, 'shortName', BRAND_DEFAULTS.shortName, SAFE_TEXT),
      tagline: readString(raw, 'tagline', BRAND_DEFAULTS.tagline, SAFE_TEXT),
      supportEmail: readString(raw, 'supportEmail', BRAND_DEFAULTS.supportEmail, SAFE_EMAIL),
      supportUrl: readString(raw, 'supportUrl', BRAND_DEFAULTS.supportUrl, SAFE_URL),
      websiteUrl: readString(raw, 'websiteUrl', BRAND_DEFAULTS.websiteUrl, SAFE_URL),
      sourceCodeUrl: readString(raw, 'sourceCodeUrl', BRAND_DEFAULTS.sourceCodeUrl, SAFE_URL),
      logo: {
        light: readString(logo, 'light', BRAND_DEFAULTS.logo.light, SAFE_URL),
        dark: readString(logo, 'dark', BRAND_DEFAULTS.logo.dark, SAFE_URL),
        mark: readString(logo, 'mark', BRAND_DEFAULTS.logo.mark, SAFE_URL),
      },
      favicon: readString(raw, 'favicon', BRAND_DEFAULTS.favicon, SAFE_URL),
      palette: {
        primary: readString(palette, 'primary', BRAND_DEFAULTS.palette.primary, HEX_COLOR),
        primaryHover:
          palette['primaryHover'] === undefined
            ? BRAND_DEFAULTS.palette.primaryHover
            : readString(palette, 'primaryHover', '', HEX_COLOR),
        accent:
          palette['accent'] === undefined
            ? BRAND_DEFAULTS.palette.accent
            : readString(palette, 'accent', '', HEX_COLOR),
        onPrimary: readString(palette, 'onPrimary', BRAND_DEFAULTS.palette.onPrimary, HEX_COLOR),
      },
      typography: {
        latin: readString(typography, 'latin', BRAND_DEFAULTS.typography.latin, SAFE_TEXT),
        devanagari: readString(
          typography,
          'devanagari',
          BRAND_DEFAULTS.typography.devanagari,
          SAFE_TEXT,
        ),
      },
      legal: {
        entity: readString(legal, 'entity', BRAND_DEFAULTS.legal.entity, SAFE_TEXT),
        jurisdiction: readString(
          legal,
          'jurisdiction',
          BRAND_DEFAULTS.legal.jurisdiction,
          SAFE_TEXT,
        ),
        license: readString(legal, 'license', BRAND_DEFAULTS.legal.license, SAFE_TEXT),
      },
      features: {
        marketingSite: readBoolean(
          features,
          'marketingSite',
          BRAND_DEFAULTS.features.marketingSite,
        ),
        pricing: readBoolean(features, 'pricing', BRAND_DEFAULTS.features.pricing),
        publicSignup: readBoolean(features, 'publicSignup', BRAND_DEFAULTS.features.publicSignup),
        platformPortal: readBoolean(
          features,
          'platformPortal',
          BRAND_DEFAULTS.features.platformPortal,
        ),
        saasBilling: readBoolean(features, 'saasBilling', BRAND_DEFAULTS.features.saasBilling),
      },
    };
  } catch {
    return null;
  }
}
