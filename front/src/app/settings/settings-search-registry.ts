/**
 * Declarative keyword registry for Settings search (#535).
 * Keep in sync with nav sections in settings.component.ts.
 * New sections must add an entry (title key + synonyms) here.
 */

export type SettingsSectionId =
  | 'general'
  | 'setup'
  | 'navigation'
  | 'access-rights'
  | 'contact'
  | 'hours'
  | 'payments'
  | 'delivery'
  | 'email'
  | 'reservations'
  | 'taxes'
  | 'kitchen-stations'
  | 'service-run'
  | 'loyalty'
  | 'printing'
  | 'mcp'
  | 'promos'
  | 'restaurant-group'
  | 'social-posts'
  | 'newsletter'
  | 'contract-templates'
  | 'providers'
  | 'translations'
  | 'security'
  | 'data-privacy';

/** Extra deep-link ids (query `?section=` or hash `#…`) → canonical section. */
export const SETTINGS_SECTION_ALIASES: Record<string, SettingsSectionId> = {
  'delivery-integrations': 'delivery',
  openinghours: 'hours',
  'opening-hours': 'hours',
  integrations: 'mcp',
  'api-mcp': 'mcp',
};

/** Public hash slug per section (e.g. `/settings#openinghours`). */
export const SETTINGS_SECTION_HASH: Record<SettingsSectionId, string> = {
  general: 'general',
  setup: 'setup',
  navigation: 'navigation',
  'access-rights': 'access-rights',
  contact: 'contact',
  hours: 'openinghours',
  payments: 'payments',
  delivery: 'delivery',
  email: 'email',
  reservations: 'reservations',
  taxes: 'taxes',
  'kitchen-stations': 'kitchen-stations',
  'service-run': 'service-run',
  loyalty: 'loyalty',
  printing: 'printing',
  mcp: 'mcp',
  promos: 'promos',
  'restaurant-group': 'restaurant-group',
  'social-posts': 'social-posts',
  newsletter: 'newsletter',
  'contract-templates': 'contract-templates',
  providers: 'providers',
  translations: 'translations',
  security: 'security',
  'data-privacy': 'data-privacy',
};

export const SETTINGS_SECTION_IDS: readonly SettingsSectionId[] = [
  'general',
  'setup',
  'navigation',
  'access-rights',
  'contact',
  'hours',
  'payments',
  'email',
  'reservations',
  'taxes',
  'kitchen-stations',
  'service-run',
  'loyalty',
  'printing',
  'mcp',
  'promos',
  'restaurant-group',
  'delivery',
  'social-posts',
  'newsletter',
  'contract-templates',
  'providers',
  'translations',
  'security',
  'data-privacy',
];

export type SettingsSearchVisibility =
  | 'always'
  | 'kitchen_bar_module'
  | 'providers_module'
  | 'contract_templates'
  | 'owner_or_admin'
  | 'owner_only';

export interface SettingsSearchFieldAnchor {
  /** DOM selector after section opens (e.g. [data-settings-anchor="passkeys"]). */
  selector: string;
  /** i18n key for field-level result subtitle. */
  labelKey: string;
  /** Extra synonyms for this field (lowercase). */
  keywords: string[];
}

export interface SettingsSearchRegistryEntry {
  sectionId: SettingsSectionId;
  /** ngx-translate key for the nav / result title. */
  titleKey: string;
  visibility: SettingsSearchVisibility;
  /** Lowercase synonyms / keywords (EN + common DE/ES/CA terms). */
  keywords: string[];
  fields?: SettingsSearchFieldAnchor[];
}

/**
 * Section + field keyword registry. Titles still come from i18n at search time.
 * Keywords are language-agnostic synonyms so operators find sections without browsing.
 */
export const SETTINGS_SEARCH_REGISTRY: readonly SettingsSearchRegistryEntry[] = [
  {
    sectionId: 'general',
    titleKey: 'SETTINGS.BUSINESS_PROFILE',
    visibility: 'always',
    keywords: [
      'business',
      'profile',
      'logo',
      'branding',
      'timezone',
      'currency',
      'negocio',
      'empresa',
      'perfil',
      'geschaeft',
      'geschäft',
      'firmenprofil',
    ],
  },
  {
    sectionId: 'setup',
    titleKey: 'SETTINGS.SETUP_TAB',
    visibility: 'always',
    keywords: ['setup', 'onboarding', 'checklist', 'configuracion', 'configuración', 'einrichtung'],
  },
  {
    sectionId: 'navigation',
    titleKey: 'SETTINGS.NAVIGATION_UI_TAB',
    visibility: 'always',
    keywords: ['navigation', 'sidebar', 'modules', 'menu', 'ui', 'navegacion', 'navegación', 'navigation'],
  },
  {
    sectionId: 'access-rights',
    titleKey: 'SETTINGS.ACCESS_RIGHTS_TAB',
    visibility: 'always',
    keywords: [
      'access',
      'rights',
      'permissions',
      'roles',
      'unmark',
      'paid',
      'permisos',
      'roles',
      'zugriffsrechte',
      'rechte',
    ],
  },
  {
    sectionId: 'contact',
    titleKey: 'SETTINGS.CONTACT_INFO',
    visibility: 'always',
    keywords: [
      'contact',
      'phone',
      'email',
      'address',
      'whatsapp',
      'maps',
      'contacto',
      'telefono',
      'teléfono',
      'kontakt',
    ],
  },
  {
    sectionId: 'hours',
    titleKey: 'SETTINGS.OPENING_HOURS',
    visibility: 'always',
    keywords: [
      'hours',
      'opening',
      'schedule',
      'horario',
      'horarios',
      'apertura',
      'oeffnungszeiten',
      'öffnungszeiten',
      'openinghours',
    ],
  },
  {
    sectionId: 'payments',
    titleKey: 'SETTINGS.PAYMENT_SETTINGS',
    visibility: 'always',
    keywords: [
      'payment',
      'payments',
      'revolut',
      'stripe',
      'verifactu',
      'tse',
      'fiscal',
      'pago',
      'pagos',
      'zahlung',
      'kasse',
    ],
  },
  {
    sectionId: 'email',
    titleKey: 'SETTINGS.EMAIL_SETTINGS',
    visibility: 'always',
    keywords: [
      'email',
      'smtp',
      'mail',
      'correo',
      'e-mail',
      'whatsapp',
      'twilio',
      'template',
    ],
  },
  {
    sectionId: 'reservations',
    titleKey: 'SETTINGS.RESERVATIONS',
    visibility: 'always',
    keywords: [
      'reservations',
      'booking',
      'prepayment',
      'reservas',
      'reserva',
      'reservierungen',
      'buchung',
    ],
  },
  {
    sectionId: 'contract-templates',
    titleKey: 'SETTINGS.CONTRACT_TEMPLATES_TAB',
    visibility: 'contract_templates',
    keywords: ['contract', 'contracts', 'templates', 'contrato', 'contratos', 'vertrag', 'vertraege'],
  },
  {
    sectionId: 'taxes',
    titleKey: 'SETTINGS.TAXES',
    visibility: 'always',
    keywords: ['tax', 'taxes', 'iva', 'vat', 'impuesto', 'impuestos', 'steuer', 'mwst', 'mehrwertsteuer'],
  },
  {
    sectionId: 'kitchen-stations',
    titleKey: 'SETTINGS.KITCHEN_STATIONS_TAB',
    visibility: 'kitchen_bar_module',
    keywords: ['kitchen', 'stations', 'kds', 'bar', 'cocina', 'estaciones', 'kueche', 'küche'],
  },
  {
    sectionId: 'service-run',
    titleKey: 'SETTINGS.NAV_SERVICE_RUN',
    visibility: 'always',
    keywords: ['service', 'run', 'servicio', 'servicerunde'],
  },
  {
    sectionId: 'loyalty',
    titleKey: 'SETTINGS.LOYALTY_TAB',
    visibility: 'always',
    keywords: ['loyalty', 'club', 'points', 'fidelidad', 'puntos', 'treue', 'treueclub'],
  },
  {
    sectionId: 'printing',
    titleKey: 'SETTINGS.PRINTING_TAB',
    visibility: 'always',
    keywords: ['print', 'printing', 'printer', 'receipt', 'impresion', 'impresión', 'drucker', 'druck'],
  },
  {
    sectionId: 'mcp',
    titleKey: 'SETTINGS.MCP_TAB',
    visibility: 'always',
    keywords: ['mcp', 'agents', 'api', 'integrations', 'agentes', 'integraciones'],
  },
  {
    sectionId: 'promos',
    titleKey: 'SETTINGS.PROMOS_TAB',
    visibility: 'always',
    keywords: ['promo', 'promos', 'promotions', 'discount', 'promociones', 'aktionen', 'rabatt'],
  },
  {
    sectionId: 'delivery',
    titleKey: 'SETTINGS.DELIVERY_TAB',
    visibility: 'always',
    keywords: [
      'delivery',
      'fee',
      'zones',
      'courier',
      'entrega',
      'reparto',
      'liefer',
      'lieferung',
      'glovo',
      'uber',
    ],
  },
  {
    sectionId: 'social-posts',
    titleKey: 'SETTINGS.SOCIAL_POSTS_TAB',
    visibility: 'always',
    keywords: ['social', 'posts', 'instagram', 'facebook', 'redes', 'socialmedia'],
  },
  {
    sectionId: 'newsletter',
    titleKey: 'SETTINGS.NEWSLETTER_TAB',
    visibility: 'always',
    keywords: ['newsletter', 'boletin', 'boletín', 'mailing'],
  },
  {
    sectionId: 'providers',
    titleKey: 'SETTINGS.PROVIDERS',
    visibility: 'providers_module',
    keywords: ['providers', 'catalog', 'supplier', 'proveedores', 'katalog', 'lieferanten'],
  },
  {
    sectionId: 'translations',
    titleKey: 'SETTINGS.TRANSLATIONS_TITLE',
    visibility: 'always',
    keywords: ['translations', 'i18n', 'locale', 'language', 'traducciones', 'uebersetzungen', 'übersetzungen'],
  },
  {
    sectionId: 'security',
    titleKey: 'SETTINGS.SECURITY',
    visibility: 'always',
    keywords: [
      'security',
      'otp',
      '2fa',
      'mfa',
      'totp',
      'password',
      'seguridad',
      'sicherheit',
      'zweifaktor',
    ],
    fields: [
      {
        selector: '[data-settings-anchor="passkeys"]',
        labelKey: 'SETTINGS.PASSKEYS_TITLE',
        keywords: [
          'passkey',
          'passkeys',
          'webauthn',
          'fingerprint',
          'face id',
          'faceid',
          'touch id',
          'touchid',
          'windows hello',
          'biometric',
          'clave de acceso',
          'llave',
          'passwortlos',
        ],
      },
      {
        selector: '[data-testid="settings-require-staff-otp"]',
        labelKey: 'SETTINGS.OTP_ENFORCE_TITLE',
        keywords: ['require otp', 'staff otp', 'enforce otp', 'otp obligatorio'],
      },
    ],
  },
  {
    sectionId: 'restaurant-group',
    titleKey: 'SETTINGS.RESTAURANT_GROUP_TAB',
    visibility: 'owner_or_admin',
    keywords: ['restaurant group', 'multi', 'chain', 'grupo', 'cadena', 'restaurantgruppe'],
  },
  {
    sectionId: 'data-privacy',
    titleKey: 'SETTINGS.DATA_AND_PRIVACY_TAB',
    visibility: 'owner_only',
    keywords: ['privacy', 'gdpr', 'rgpd', 'data', 'export', 'delete', 'privacidad', 'datenschutz'],
  },
];

export interface SettingsSearchHit {
  trackId: string;
  sectionId: SettingsSectionId;
  titleKey: string;
  fieldLabelKey?: string;
  fieldSelector?: string;
}

function normalizeQuery(q: string): string {
  return q
    .trim()
    .toLowerCase()
    .normalize('NFD')
    .replace(/\p{M}/gu, '');
}

function matchesKeyword(haystack: string, needle: string): boolean {
  const h = normalizeQuery(haystack);
  const n = normalizeQuery(needle);
  if (!n) return false;
  return h.includes(n) || n.includes(h);
}

/**
 * Ranked search over the registry. Caller supplies translated titles and visibility filter.
 */
export function searchSettingsRegistry(
  query: string,
  opts: {
    isVisible: (entry: SettingsSearchRegistryEntry) => boolean;
    resolveTitle: (titleKey: string) => string;
  }
): SettingsSearchHit[] {
  const q = normalizeQuery(query);
  if (!q) return [];

  const hits: SettingsSearchHit[] = [];
  const seen = new Set<string>();

  for (const entry of SETTINGS_SEARCH_REGISTRY) {
    if (!opts.isVisible(entry)) continue;

    const title = opts.resolveTitle(entry.titleKey);
    const sectionMatch =
      matchesKeyword(title, q) ||
      matchesKeyword(entry.sectionId, q) ||
      entry.keywords.some((kw) => matchesKeyword(kw, q));

    if (sectionMatch) {
      const trackId = entry.sectionId;
      if (!seen.has(trackId)) {
        seen.add(trackId);
        hits.push({
          trackId,
          sectionId: entry.sectionId,
          titleKey: entry.titleKey,
        });
      }
    }

    for (const field of entry.fields ?? []) {
      const fieldTitle = opts.resolveTitle(field.labelKey);
      const fieldMatch =
        matchesKeyword(fieldTitle, q) || field.keywords.some((kw) => matchesKeyword(kw, q));
      if (!fieldMatch && !sectionMatch) continue;
      if (!fieldMatch) continue;
      const trackId = `${entry.sectionId}::${field.selector}`;
      if (seen.has(trackId)) continue;
      seen.add(trackId);
      hits.push({
        trackId,
        sectionId: entry.sectionId,
        titleKey: entry.titleKey,
        fieldLabelKey: field.labelKey,
        fieldSelector: field.selector,
      });
    }
  }

  return hits;
}
