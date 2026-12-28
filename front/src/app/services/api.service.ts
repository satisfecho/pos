import { Injectable, inject, signal, PLATFORM_ID } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { HttpClient, HttpHeaders, HttpParams } from '@angular/common/http';
import {
  Observable,
  BehaviorSubject,
  tap,
  Subject,
  catchError,
  of,
  map,
  finalize,
  filter,
  take,
} from 'rxjs';
import { environment } from '../../environments/environment';
import { LanguageService } from './language.service';
import { normalizeStaffHomeMode, type StaffHomeMode } from '../shared/staff-home';

// Interfaces
export type UserRole = 'owner' | 'admin' | 'kitchen' | 'bartender' | 'waiter' | 'receptionist' | 'accountant' | 'courier' | 'provider' | 'platform_operator';

/** Staff sidebar/dashboard/route modules (tenant owner toggles in Settings). */
export type TenantUiModuleKey =
  | 'tables'
  | 'working_plan'
  | 'providers'
  | 'reservations'
  | 'kitchen_bar'
  | 'inventory'
  | 'contracts'
  | 'users';

/** Legacy default when tenant.ui_modules is unset (existing tenants). New signups get backend defaults at registration. */
export const DEFAULT_TENANT_UI_MODULES: Record<TenantUiModuleKey, boolean> = {
  tables: true,
  working_plan: true,
  providers: true,
  reservations: true,
  kitchen_bar: true,
  inventory: true,
  contracts: true,
  users: true,
};

export interface User {
  id?: number;
  email: string;
  full_name?: string;
  tenant_id?: number | null;
  provider_id?: number | null;
  role: UserRole;
}

export interface UserCreate {
  email: string;
  password: string;
  full_name?: string;
  role: UserRole;
}

export interface UserUpdate {
  email?: string;
  full_name?: string;
  role?: UserRole;
  password?: string;
  /** Required when setting password: caller's current password (re-auth). */
  actor_current_password?: string;
}

export type StaffContractKind = 'employee' | 'freelancer';
export type StaffContractStatus =
  | 'draft'
  | 'pending_signature'
  | 'active'
  | 'expired'
  | 'superseded';
export type StaffContractPaymentStructure = 'payroll' | 'invoice';

export interface StaffContract {
  id: number;
  tenant_id: number;
  contract_group_id: string;
  version: number;
  subject_user_id: number;
  subject_email?: string | null;
  subject_full_name?: string | null;
  kind: StaffContractKind;
  status: StaffContractStatus;
  role_title: string;
  start_date?: string | null;
  end_date?: string | null;
  compensation_summary?: string | null;
  tax_identifier_subject?: string | null;
  payment_structure: StaffContractPaymentStructure;
  payment_terms?: string | null;
  jurisdiction_note?: string | null;
  template_key?: string | null;
  notes_internal?: string | null;
  has_document: boolean;
  document_uploaded_at?: string | null;
  created_by_user_id?: number | null;
  created_at: string;
  updated_at: string;
}

export interface StaffContractCreate {
  subject_user_id: number;
  kind: StaffContractKind;
  status?: StaffContractStatus;
  role_title?: string;
  start_date?: string | null;
  end_date?: string | null;
  compensation_summary?: string | null;
  tax_identifier_subject?: string | null;
  payment_structure?: StaffContractPaymentStructure | null;
  payment_terms?: string | null;
  jurisdiction_note?: string | null;
  template_key?: string | null;
  notes_internal?: string | null;
}

export interface StaffContractUpdate {
  kind?: StaffContractKind;
  status?: StaffContractStatus;
  role_title?: string;
  start_date?: string | null;
  end_date?: string | null;
  compensation_summary?: string | null;
  tax_identifier_subject?: string | null;
  payment_structure?: StaffContractPaymentStructure | null;
  payment_terms?: string | null;
  jurisdiction_note?: string | null;
  template_key?: string | null;
  notes_internal?: string | null;
}

export interface StaffContractTemplate {
  id: number;
  tenant_id: number;
  template_key: string;
  name: string;
  body: string;
  locale?: string | null;
  kind?: StaffContractKind | null;
  created_at: string;
  updated_at: string;
}

export interface StaffContractTemplatePreset {
  id: number;
  region_code: string;
  locale: string;
  template_key: string;
  name: string;
  body: string;
  kind?: StaffContractKind | null;
  relevance: string;
}

export interface StaffContractTemplateCreate {
  template_key: string;
  name: string;
  body?: string;
  locale?: string | null;
  kind?: StaffContractKind | null;
}

export interface StaffContractTemplateUpdate {
  name?: string;
  body?: string;
  locale?: string | null;
  kind?: StaffContractKind | null;
}

export interface Shift {
  id: number;
  tenant_id: number;
  user_id: number;
  user_name: string;
  user_role: string;
  date: string;
  start_time: string;
  end_time: string;
  label: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface ShiftCreate {
  user_id: number;
  date: string;
  start_time: string;
  end_time: string;
  label?: string | null;
}

export interface ShiftUpdate {
  user_id?: number;
  date?: string;
  start_time?: string;
  end_time?: string;
  label?: string | null;
}

/** Same as backend ShiftBulkCreate: weekdays 0=Sunday .. 6=Saturday (Date.getDay()). */
export interface ShiftBulkCreate {
  user_id: number;
  year: number;
  month: number;
  weekdays: number[];
  start_time: string;
  end_time: string;
  label?: string | null;
  skip_days_with_existing_shift?: boolean;
}

export interface ShiftBulkResult {
  created_count: number;
  skipped_existing_count: number;
}

/** Copy one Mon–Sun week of shifts to another week (both starts must be Mondays). */
export interface ShiftWeekCopy {
  source_week_start: string;
  target_week_start: string;
  skip_days_with_existing_shift?: boolean;
}

export interface ShiftWeekCopyResult {
  created_count: number;
  skipped_existing_count: number;
}

export interface PlannedVsActualRow {
  user_id: number;
  user_name: string;
  date: string;
  planned_minutes: number;
  actual_minutes: number;
  variance_minutes: number;
}

export interface ScheduleComplianceWarning {
  code: string;
  user_id?: number;
  user_name?: string;
  week_start?: string;
  planned_minutes?: number;
  limit_minutes?: number;
  after_shift_id?: number;
  before_shift_id?: number;
  gap_minutes?: number;
  required_min_rest_minutes?: number;
  year?: number;
  warn_at_minutes?: number;
}

/** Recorded clock-in/out (attendance), not the planned working plan shift. */
export interface WorkSession {
  id: number;
  tenant_id: number;
  user_id: number;
  user_name: string;
  started_at: string;
  ended_at: string | null;
  duration_minutes: number | null;
  /** Net work minutes while session is open (breaks excluded). Mirrors server open_duration_minutes. */
  open_duration_minutes?: number | null;
  contract_threshold_minutes?: number;
  over_contract?: boolean;
  start_ip: string | null;
  end_ip: string | null;
  on_break?: boolean;
  break_started_at?: string | null;
  /** Total break seconds (completed + in-progress), server-computed. */
  break_seconds_total?: number;
  user_role?: string | null;
}

export interface ClockQrStatus {
  clock_qr_required: boolean;
  clock_qr_location_verify: boolean;
}

export interface WorkSessionClockPayload {
  clock_qr?: string | null;
  latitude?: number | null;
  longitude?: number | null;
}

/** Net worked seconds from wall time minus server break total (keeps UI in sync between polls). */
export function workSessionNetWorkSeconds(ws: WorkSession | null | undefined): number {
  if (!ws || ws.ended_at) return 0;
  const start = new Date(ws.started_at).getTime();
  if (Number.isNaN(start)) return 0;
  const wall = Math.max(0, (Date.now() - start) / 1000);
  const br = ws.break_seconds_total ?? 0;
  return Math.max(0, wall - br);
}

/** Whether an open work session has reached the contract-length threshold (client clock). */
export function workSessionOpenExceedsContract(ws: WorkSession | null | undefined): boolean {
  if (!ws || ws.ended_at) return false;
  if (ws.over_contract === true) return true;
  const threshold = ws.contract_threshold_minutes ?? 480;
  const nm = ws.open_duration_minutes;
  if (nm != null && nm >= 0) {
    return nm >= threshold;
  }
  const netSec = workSessionNetWorkSeconds(ws);
  return netSec >= threshold * 60;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
}

export interface RegisterResponse {
  status: string;
  tenant_id?: number;
  provider_id?: number;
  email: string;
  email_verified?: boolean;
  verification_required?: boolean;
  verification_email_sent?: boolean;
}

/** One catalog tier from GET /saas/config (multi-tier ready; #328) */
export interface SaasPlanTier {
  id: string;
  trial_days: number;
  price_cents: number;
  currency: string;
  interval: string;
}

/** Platform SaaS subscription / hard paywall (issue #296) */
export interface SaasSubscription {
  enabled: boolean;
  trial_days: number;
  price_cents: number;
  currency: string;
  stripe_checkout_available: boolean;
  /** Forward-compatible plan catalog; omit or empty → use top-level price fields */
  plans?: SaasPlanTier[];
  status?: string;
  has_access?: boolean;
  trial_ends_at?: string | null;
  subscription_ends_at?: string | null;
}

/** Provider portal types */
export interface ProviderInfo {
  id: number;
  name: string;
  token: string;
  url?: string | null;
  is_active: boolean;
  full_company_name?: string | null;
  address?: string | null;
  tax_number?: string | null;
  phone?: string | null;
  email?: string | null;
  bank_iban?: string | null;
  bank_bic?: string | null;
  bank_name?: string | null;
  bank_account_holder?: string | null;
}

/** Courier portal types */
export interface CourierInfo {
  id: number;
  email: string;
  full_name?: string | null;
  role: string;
  tenant_id: number | null;
  tenant_name?: string | null;
}

export interface CustomerInfo {
  id: number;
  email: string;
  full_name?: string | null;
  phone?: string | null;
  business_name?: string | null;
  tax_id?: string | null;
  address?: string | null;
  email_verified: boolean;
  mfa_enabled?: boolean;
  created_at?: string | null;
}

export interface CustomerMfaStatus {
  mfa_enabled: boolean;
  email_verified: boolean;
  recovery_codes_remaining: number;
}

export interface CustomerOrderSummary {
  id: number;
  tenant_id: number;
  status: string;
  order_channel: string;
  customer_name?: string | null;
  created_at?: string | null;
  paid_at?: string | null;
  /** Tenant fiscal_mode for this order's restaurant (#584). */
  fiscal_mode?: string;
  /** True when restaurant fiscal_mode is test or live. */
  fiscal_invoicing_available?: boolean;
  /** True when an active fiscal alta exists. */
  has_fiscal_invoice?: boolean;
  /** True when fiscal is on and order is paid/completed. */
  invoice_eligible?: boolean;
}

export interface PlatformInfo {
  id: number;
  email: string;
  full_name?: string | null;
  role: string;
}

export interface PlatformMailSettings {
  smtp_host?: string | null;
  smtp_port?: number | null;
  smtp_use_tls?: boolean | null;
  smtp_user?: string | null;
  smtp_password_set?: boolean;
  email_from?: string | null;
  email_from_name?: string | null;
  locale: string;
  smtp_configured?: boolean;
  updated_at?: string | null;
}

export interface PlatformSupportContact {
  id?: number | null;
  display_name: string;
  whatsapp: string;
  sort_order?: number;
  enabled?: boolean;
}

export interface PlatformActivationSettings {
  enabled: boolean;
  notify_emails?: string | null;
  event_first_menu_item: boolean;
  event_first_table: boolean;
  event_first_qr_menu: boolean;
  event_first_order: boolean;
  event_first_staff: boolean;
  event_three_login_days: boolean;
  daily_summary_enabled: boolean;
  daily_summary_send_time: string;
  daily_summary_last_sent_on?: string | null;
  primary_recipient?: string | null;
  updated_at?: string | null;
}

export interface PlatformSignupCongratsSettings {
  enabled: boolean;
  delay_days: number;
  cc_email?: string | null;
  eligible_from?: string | null;
  updated_at?: string | null;
  supported_locales?: string[];
}

export interface PlatformSignupCongratsTemplate {
  locale: string;
  subject: string;
  body_html: string;
  is_default?: boolean;
}

export interface PlatformSignupCongratsLog {
  id?: number | null;
  tenant_id: number;
  locale: string;
  status: string;
  error_message?: string | null;
  sent_at?: string | null;
  created_at?: string | null;
}

export interface PlatformFeatureDigestAudience {
  subscribed_owners: number;
  sample_emails: string[];
}

export interface PlatformFeatureDigestCampaign {
  id: number;
  subject: string;
  status: string;
  schedule_at: string;
  recipient_count: number;
  sent_count: number;
  failed_count: number;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PlatformTenantSummary {
  id: number;
  name: string;
  created_at: string;
  owner_email?: string | null;
  owner_name?: string | null;
  owner_login_count?: number;
  owner_last_login_at?: string | null;
  tenant_login_count?: number;
  tenant_last_login_at?: string | null;
  tenant_email?: string | null;
  tenant_phone?: string | null;
  public_slug?: string | null;
  city?: string | null;
  product_count: number;
  table_count: number;
  user_count: number;
  order_count: number;
  reservation_count: number;
  signup_referrer_host?: string | null;
  signup_utm_source?: string | null;
  signup_utm_medium?: string | null;
  signup_utm_campaign?: string | null;
  signup_landing_path?: string | null;
  signup_source_category?: string | null;
}

export interface PlatformSignupAttributionResponse {
  days: number;
  signup_total: number;
  visit_total: number;
  conversion_percent?: number | null;
  by_category: { category: string; signups: number }[];
  visit_by_category: { category: string; visits: number }[];
  sources: { name: string; signups: number; percent: number }[];
  top_referrers: { host: string; signups: number }[];
}

export interface PlatformActiveTenant {
  id: number;
  name: string;
  login_count: number;
  last_login_at?: string | null;
  owner_email?: string | null;
  owner_name?: string | null;
}

export interface PlatformStaffContact {
  email: string;
  full_name?: string | null;
  role: string;
  login_count?: number;
  last_login_at?: string | null;
}

export interface PlatformTenantDetail extends PlatformTenantSummary {
  business_type?: string | null;
  description?: string | null;
  address?: string | null;
  website?: string | null;
  staff_users: PlatformStaffContact[];
}

export interface PlatformLoginSummary {
  logged_in_at: string;
  role?: string | null;
  tenant_id?: number | null;
  tenant_name?: string | null;
  login_scope?: string | null;
  user_email?: string | null;
}

export interface PlatformUsageDay {
  date: string;
  logins: number;
  signups: number;
}

export interface PlatformMetrics {
  tenant_count: number;
  signups_last_30_days: number;
  logins_total: number;
  logins_last_24_hours: number;
  logins_last_7_days: number;
  last_login_at?: string | null;
  recent_tenants: PlatformTenantSummary[];
  recent_logins: PlatformLoginSummary[];
  usage_days?: number;
  usage_series?: PlatformUsageDay[];
  /** @deprecated Prefer usage_series */
  usage_last_30_days?: PlatformUsageDay[];
  top_active_tenants?: PlatformActiveTenant[];
}

export interface PlatformUsageSeries {
  usage_days: number;
  usage_series: PlatformUsageDay[];
  top_active_tenants?: PlatformActiveTenant[];
}

export interface CourierOrderSummary {
  id: number;
  status: string;
  customer_name: string | null;
  created_at: string;
  item_summary: string;
  pickup_name: string | null;
  pickup_address: string | null;
  pickup_latitude?: number | null;
  pickup_longitude?: number | null;
  delivery_address?: string | null;
  delivery_latitude?: number | null;
  delivery_longitude?: number | null;
  customer_phone?: string | null;
  courier_user_id?: number | null;
  order_channel?: string | null;
  total_cents?: number;
  allowed_actions?: string[];
}

export interface CourierOrderItem {
  product_name: string;
  quantity: number;
  notes: string | null;
  customization_summary: string | null;
}

export interface CourierOrderDetail extends CourierOrderSummary {
  delivery_notes: string | null;
  delivery_address: string | null;
  customer_phone?: string | null;
  courier_user_id?: number | null;
  order_channel?: string | null;
  external_order_ref: string | null;
  total_cents: number;
  items: CourierOrderItem[];
  allowed_actions?: string[];
}

export type CourierOrderAction = 'accept' | 'reject' | 'picked_up' | 'delivered';


export interface ProviderRegisterData {
  provider_name: string;
  email: string;
  password: string;
  full_name?: string | null;
  full_company_name?: string | null;
  address?: string | null;
  tax_number?: string | null;
  phone?: string | null;
  bank_iban?: string | null;
  bank_bic?: string | null;
  bank_name?: string | null;
  bank_account_holder?: string | null;
}

export interface ProviderUpdateData {
  full_company_name?: string | null;
  address?: string | null;
  tax_number?: string | null;
  phone?: string | null;
  email?: string | null;
  bank_iban?: string | null;
  bank_bic?: string | null;
  bank_name?: string | null;
  bank_account_holder?: string | null;
}

export interface ProviderCatalogItem {
  id: number;
  name: string;
  category?: string | null;
  subcategory?: string | null;
}

export interface ProviderProductItem {
  id: number;
  catalog_id: number;
  catalog_name?: string | null;
  name: string;
  price_cents?: number | null;
  availability: boolean;
  image_url?: string | null;
  external_id: string;
  country?: string | null;
  region?: string | null;
  volume_ml?: number | null;
  unit?: string | null;
  detailed_description?: string | null;
  grape_variety?: string | null;
  wine_style?: string | null;
  vintage?: number | null;
  winery?: string | null;
  aromas?: string | null;
  elaboration?: string | null;
}

export interface ProviderProductCreate {
  catalog_id?: number | null;
  name: string;
  category?: string | null;
  subcategory?: string | null;
  description?: string | null;
  brand?: string | null;
  barcode?: string | null;
  external_id?: string;
  price_cents?: number | null;
  availability?: boolean;
  country?: string | null;
  region?: string | null;
  grape_variety?: string | null;
  volume_ml?: number | null;
  unit?: string | null;
  detailed_description?: string | null;
  wine_style?: string | null;
  vintage?: number | null;
  winery?: string | null;
  aromas?: string | null;
  elaboration?: string | null;
}

export interface ProviderProductUpdate {
  name?: string | null;
  price_cents?: number | null;
  availability?: boolean | null;
  country?: string | null;
  region?: string | null;
  grape_variety?: string | null;
  volume_ml?: number | null;
  unit?: string | null;
  detailed_description?: string | null;
  wine_style?: string | null;
  vintage?: number | null;
  winery?: string | null;
  aromas?: string | null;
  elaboration?: string | null;
}

export interface ProviderProduct {
  id: number;
  catalog_id: number;
  provider_id: number;
  external_id: string;
  name: string;
  price_cents?: number | null;
  availability: boolean;
  image_filename?: string | null;
  country?: string | null;
  region?: string | null;
  volume_ml?: number | null;
  unit?: string | null;
  [key: string]: unknown;
}

/** Product row in GET /public/tenants/{id}/menu (marketing / public menu page). */
export interface PublicTenantMenuProduct {
  id: number;
  name: string;
  price_cents: number;
  price_formatted: string;
  list_price_cents?: number | null;
  list_price_formatted?: string | null;
  promo_label?: string | null;
  promo_percent_off?: number | null;
  description: string | null;
  category: string | null;
  subcategory: string | null;
  image_url: string | null;
  available: boolean;
  stock_alert_enabled?: boolean;
  stock_qty?: number;
  stock_alert_level?: number;
}

/** Category group in GET /public/tenants/{id}/menu. */
export interface PublicTenantMenuCategory {
  id: string;
  name: string;
  products: PublicTenantMenuProduct[];
}

/** GET /public/tenants/{id}/menu — read-only grouped menu (no auth). */
export interface PublicTenantMenuResponse {
  tenant_id: number;
  tenant_name: string;
  currency: string;
  lang: string;
  categories: PublicTenantMenuCategory[];
}

/** Public tenant info for landing page / tenant picker / book page. */
export interface TenantSummary {
  id: number;
  name: string;
  logo_filename: string | null;
  header_background_filename?: string | null;
  description?: string | null;
  phone?: string | null;
  email?: string | null;
  whatsapp?: string | null;
  /** Mailing / street address (shown on public book and reservation pages when set). */
  address?: string | null;
  /** City used in public menu slug (name-city, #413). */
  city?: string | null;
  /** Unique public path for /public-menu/{slug} and /{slug}/book; numeric id still works. */
  public_slug?: string | null;
  /** Optional BYOD hostname (e.g. menu.restaurant.com); Host → public menu (#570). */
  custom_domain?: string | null;
  /** menu_first (default) | storefront — custom-domain guest home (#595). */
  public_layout_template?: 'menu_first' | 'storefront' | string | null;
  storefront_nav_about?: boolean;
  storefront_nav_book?: boolean;
  storefront_nav_waitlist?: boolean;
  opening_hours?: string | null;
  /** Google review URL (tenant settings). */
  public_google_review_url?: string | null;
  /** Background color for public pages (hex, e.g. #1E22AA for RAL5002 Azul). */
  public_background_color?: string | null;
  /** Primary CTA / button colour on public pages (hex). Null → front blue OOBE default. */
  public_primary_color?: string | null;
  /** Google Maps URL (tenant settings). */
  public_google_maps_url?: string | null;
  /** Token for take-away/home ordering when a table is configured (e.g. named "Take away"). */
  take_away_table_token?: string | null;
  /** Reservation rules (public book and reservation view; mirrors backend TenantSummary). */
  reservation_prepayment_cents?: number | null;
  reservation_prepayment_text?: string | null;
  reservation_cancellation_policy?: string | null;
  reservation_arrival_tolerance_minutes?: number | null;
  reservation_dress_code?: string | null;
  /** OpenStreetMap share URL (openstreetmap.org). */
  public_openstreetmap_url?: string | null;
  /** Restaurant website (http(s), from tenant settings). */
  website?: string | null;
  /** Effective legal URLs (tenant-specific or server default). */
  terms_of_service_url?: string | null;
  privacy_policy_url?: string | null;
  /** IANA timezone for reservation date/time UX (e.g. Europe/Madrid). */
  timezone?: string | null;
  /** Optional max guests per time slot (tenant cap); for book UI limits */
  reservation_max_guests_per_slot?: number | null;
  /** Guest birthday capture on public book (month/day only). */
  guest_birthday_capture_enabled?: boolean;
  guest_birthday_marketing_enabled?: boolean;
  guest_birthday_consent_text?: string | null;
  /** SMS marketing consent on public book (#592). */
  sms_marketing_enabled?: boolean;
  sms_consent_text?: string | null;
  /** Public careers / Trabaja con nosotros (#447). */
  careers_enabled?: boolean;
  careers_why_text?: string | null;
  careers_retention_days?: number;
}

export interface PublicCareersInfo {
  tenant_id: number;
  tenant_name: string;
  enabled: boolean;
  why_text: string | null;
  retention_days: number;
  public_background_color?: string | null;
  public_primary_color?: string | null;
  logo_filename?: string | null;
  header_background_filename?: string | null;
  address?: string | null;
  public_google_maps_url?: string | null;
  public_openstreetmap_url?: string | null;
  public_slug?: string | null;
}

export interface CareerApplication {
  id: number;
  status: 'new' | 'contacted' | 'closed' | string;
  name: string;
  email: string;
  phone: string;
  message: string;
  cv_original_name?: string | null;
  has_cv: boolean;
  expires_at?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

/** Planned opening-hours baselines and date overrides (issue #194). */
export interface OpeningHoursBaselineRow {
  id: number;
  effective_from: string;
  opening_hours: string;
  note?: string | null;
  created_at?: string | null;
}

export interface OpeningHoursOverrideRow {
  id: number;
  date_from: string;
  date_to: string;
  closed: boolean;
  opening_hours?: string | null;
  note?: string | null;
  created_at?: string | null;
}

export interface OpeningHoursScheduleResponse {
  baselines: OpeningHoursBaselineRow[];
  overrides: OpeningHoursOverrideRow[];
}

/** GET /public/legal-urls — product-wide defaults from server config. */
export interface PublicLegalUrls {
  terms_of_service_url: string | null;
  privacy_policy_url: string | null;
}

/** GET /reservations/book-calendar — one month of open/closed days from opening hours. */
export interface ReservationBookCalendarDay {
  date: string;
  state: 'open' | 'closed';
}

export interface ReservationBookCalendarResponse {
  year: number;
  month: number;
  days: ReservationBookCalendarDay[];
}

/** GET /reservations/book-week-slots — Mon–Sun grid of slot states for public booking. */
export type ReservationBookWeekSlotState =
  | 'available'
  | 'full'
  | 'past'
  | 'closed_day'
  | 'out_of_hours'
  | 'out_of_range';

export interface ReservationBookWeekDay {
  date: string;
  cells: Record<string, ReservationBookWeekSlotState>;
}

export interface ReservationBookWeekSlotsResponse {
  week_start: string;
  earliest_week_monday: string;
  times: string[];
  days: ReservationBookWeekDay[];
}

/** GET /reservations/book-month-day-states — one month of aggregate day states for the public month grid. */
export interface ReservationBookMonthDayState {
  date: string;
  state: ReservationBookWeekSlotState;
}

export interface ReservationBookMonthDayStatesResponse {
  year: number;
  month: number;
  days: ReservationBookMonthDayState[];
}

/** GET /public/tenants/{id}/reservation-book-zones — active floors with tables for public /book. */
export interface ReservationBookZone {
  id: number;
  name: string;
  sort_order: number;
  /** indoor | outdoor | any — matches reservation seating preference */
  seating_zone?: string;
}

export interface ReservationBookZonesResponse {
  floors: ReservationBookZone[];
}

/** GET /reservations/book-day-slots — times + cells for one day (dropdown after date pick). */
export interface ReservationBookDaySlotsResponse {
  date: string;
  times: string[];
  cells: Record<string, ReservationBookWeekSlotState>;
}

/** One restaurant when several share the same printed table name. */
export interface PublicTableLookupChoice {
  tenant_id: number;
  tenant_name: string;
  table_name: string;
}

/** GET /public/table-lookup - confirm a presented token, or QR-required hints for a printed name. */
export interface PublicTableLookupResponse {
  table_token: string | null;
  ambiguous: boolean;
  qr_required?: boolean;
  tenant_id?: number;
  tenant_name?: string;
  table_name?: string;
  choices: PublicTableLookupChoice[];
}

/** GET /public/demo-table - tenant 1 Take Away token for the landing demo. */
export interface PublicDemoTableResponse {
  table_token: string;
}

/** Staff list + public submit response context */
export interface GuestFeedback {
  id: number;
  created_at: string | null;
  rating: number;
  comment: string | null;
  contact_name: string | null;
  contact_email: string | null;
  contact_phone: string | null;
  reservation_id: number | null;
  reservation_date?: string | null;
  reservation_time?: string | null;
  reservation_customer_name?: string | null;
  client_ip?: string | null;
  client_user_agent?: string | null;
}

/** Staff analytics from GET /tenant/guest-feedback/summary. */
export interface GuestFeedbackSummary {
  days: number;
  total_count: number;
  average_rating: number | null;
  rating_counts: Record<string, number>;
  with_comment_count: number;
  with_contact_count: number;
  by_day: Array<{ date: string; count: number; average_rating: number | null }>;
}

/** Club loyalty (#327 / #343) */
export interface LoyaltyWalletStatus {
  apple_wallet_configured?: boolean;
  google_wallet_configured?: boolean;
  apple_wallet_available?: boolean;
  google_wallet_available?: boolean;
  detail?: string;
  membership_id?: number;
  apple_pkpass_path?: string;
  google_save_url?: string;
}

/** Price promotions (#322) */
export interface PricePromotion {
  id: number;
  tenant_id: number;
  name: string;
  promo_type: string;
  percent_off: number;
  category: string;
  channels?: string[] | null;
  starts_at?: string | null;
  ends_at?: string | null;
  days_of_week?: number[] | null;
  start_time_local?: string | null;
  end_time_local?: string | null;
  stackable: boolean;
  enabled: boolean;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface LoyaltyProgram {
  id: number;
  tenant_id: number;
  enabled: boolean;
  program_name: string;
  mode: 'points' | 'stamps' | string;
  earn_units_per_order: number;
  redemption_threshold: number;
  reward_discount_cents: number;
  /** Extra units once per year when member pays on birthday (0 = off). */
  birthday_bonus_units?: number;
  /** VIP silver threshold on lifetime earn (0 = off). */
  vip_silver_min_lifetime_units?: number;
  /** VIP gold threshold on lifetime earn (0 = off). */
  vip_gold_min_lifetime_units?: number;
  /** Units awarded to referrer on successful referred join (0 = off). */
  referral_bonus_units?: number;
  /** Units awarded to invitee on referred join (0 = off). */
  referral_invitee_bonus_units?: number;
  /** When false, Apple/Google pass issuance is off; balance card still works (#343). */
  wallet_passes_enabled?: boolean;
  created_at?: string | null;
  updated_at?: string | null;
  wallet?: LoyaltyWalletStatus;
  join_path?: string;
}

export interface LoyaltyProgramPublic {
  tenant_id: number;
  tenant_name: string;
  program_name: string;
  mode: string;
  earn_units_per_order: number;
  redemption_threshold: number;
  reward_discount_cents: number;
  vip_silver_min_lifetime_units?: number;
  vip_gold_min_lifetime_units?: number;
  referral_bonus_units?: number;
  wallet?: LoyaltyWalletStatus;
}

export interface PrintBridgeStatus {
  agent_online: boolean;
  online_count: number;
  agent_count: number;
  last_seen_at: string | null;
  online_window_seconds: number;
  expected_agent_version?: string | null;
  reported_agent_version?: string | null;
  update_available?: boolean;
  update_url?: string | null;
  docs_url?: string | null;
  /** Kitchen/bar ticket layout: classic (default) or compact (#674). */
  kitchen_ticket_layout?: 'classic' | 'compact' | string | null;
}

export interface PrintJob {
  id: number;
  tenant_id: number;
  job_type: 'kitchen' | 'receipt' | string;
  printer_role: string;
  status: string;
  order_id: number | null;
  payload: Record<string, unknown>;
  created_by_user_id?: number | null;
  claimed_by_agent_id?: number | null;
  claimed_at?: string | null;
  completed_at?: string | null;
  error_message?: string | null;
  created_at?: string | null;
}

export interface PrintJobCreateResponse {
  job: PrintJob;
  bridge: PrintBridgeStatus;
}

export interface PrintAgentPrinterReport {
  role?: string;
  host?: string;
  port?: number;
  model?: string;
  source?: string;
}

export interface PrintAgentLastReport {
  reported_at?: string;
  dry_run?: boolean;
  agent_version?: string;
  script_sha256?: string;
  printers?: PrintAgentPrinterReport[];
}

export interface PrintAgent {
  id: number;
  tenant_id: number;
  device_id: string;
  display_name: string;
  last_seen_at: string | null;
  revoked_at: string | null;
  created_at?: string | null;
  online: boolean;
  /** Hosts / model probe from the last agent heartbeat */
  last_report?: PrintAgentLastReport | null;
  agent_version?: string | null;
  expected_agent_version?: string | null;
  update_available?: boolean;
  update_url?: string | null;
  /** Present only on create response */
  token?: string;
}

/** Tenant MCP integration (#494) */
export interface McpRateLimits {
  per_key_per_minute: number;
  per_key_per_hour: number;
  per_tenant_per_minute: number;
  heavy_report_per_minute: number;
  write_menu_per_minute: number;
}

export interface McpSettings {
  mcp_enabled: boolean;
  mcp_admin_may_manage_keys: boolean;
  platform_enabled: boolean;
  server_url: string;
  can_manage_keys: boolean;
  rate_limits?: McpRateLimits;
}

export interface McpRemoteSnippet {
  command: string;
  args: string[];
  env: Record<string, string>;
}

export interface McpClientConfig {
  transport: string;
  url: string;
  headers: Record<string, string>;
  /** Agent-neutral mcp-remote bridge snippet */
  mcp_remote?: McpRemoteSnippet;
  /** Alias of mcp_remote for older clients / docs */
  claude_desktop_mcp_remote?: McpRemoteSnippet;
  rate_limits?: McpRateLimits;
}

export interface McpKey {
  id: number;
  name: string;
  scope: string;
  token_prefix: string;
  created_by_user_id?: number | null;
  last_used_at: string | null;
  revoked_at: string | null;
  created_at?: string | null;
  active: boolean;
  /** Present only on create/rotate */
  token?: string;
  client_config?: McpClientConfig;
}

export interface McpAuditEvent {
  id: number;
  key_id: number | null;
  tool_name: string;
  args_summary: string;
  client_ip: string | null;
  success: boolean;
  error_message: string | null;
  created_at: string | null;
}

export interface LoyaltyMembership {
  id: number;
  tenant_id: number;
  program_id: number;
  billing_customer_id?: number | null;
  display_name: string;
  email?: string | null;
  phone?: string | null;
  balance: number;
  lifetime_earn_units?: number;
  vip_tier?: 'silver' | 'gold' | string | null;
  referral_code?: string | null;
  referred_by_membership_id?: number | null;
  member_token?: string;
  birthday_month?: number | null;
  birthday_day?: number | null;
  birthday_bonus_year?: number | null;
  joined_at?: string | null;
  updated_at?: string | null;
}

export interface Product {
  id?: number;
  name: string;
  price_cents: number;
  cost_cents?: number | null;
  tenant_id?: number;
  image_filename?: string;
  ingredients?: string;
  image_size_bytes?: number | null;
  image_size_formatted?: string | null;
  category?: string; // Main category: "Starters", "Main Course", "Desserts", "Beverages", "Sides"
  subcategory?: string; // Subcategory: "Red Wine", "Appetizers", etc.
  tax_id?: number | null; // Override default tax for this product
  available_from?: string | null; // YYYY-MM-DD; customer menu shows from this date
  available_until?: string | null; // YYYY-MM-DD; customer menu shows until this date
  // Legacy fields (for menu products from catalog)
  category_code?: string; // Category code for i18n: "STARTERS", "MAIN_COURSE", "BEVERAGES", etc.
  subcategory_codes?: string[]; // Subcategory codes for i18n: ["WINE_RED", "WINE_BY_GLASS"], etc.
  // Wine details (for catalog products)
  description?: string;
  detailed_description?: string;
  country?: string;
  region?: string;
  wine_type?: string; // "Red Wine", "White Wine", "Sparkling Wine", etc.
  wine_style?: string;
  vintage?: number;
  winery?: string;
  grape_variety?: string;
  aromas?: string;
  elaboration?: string;
  _source?: string; // "tenant_product" or "product" to distinguish between TenantProduct and legacy Product
  /** Optional customization questions (e.g. doneness, spice level) */
  questions?: ProductQuestion[];
  /** Prep station for KDS (/kitchen vs /bar); null = use tenant default by category */
  kitchen_station_id?: number | null;
  /** Ready-made / packaged: order lines skip kitchen/bar KDS (#454) */
  skip_kitchen?: boolean;
  /** Serving course 1-9 for KDS pacing (#511); default 1 */
  course?: number;
  /** Optional expected prep minutes for kitchen SLA; null = use category default */
  expected_prep_minutes?: number | null;
  /** Sellable-unit stock alert (Products UI) */
  stock_alert_enabled?: boolean;
  stock_qty?: number;
  stock_alert_level?: number;
  /** Live promo pricing (#322) from public/QR menu */
  list_price_cents?: number | null;
  promo_label?: string | null;
  promo_percent_off?: number | null;
  /** inclusive (default) | exclusive — display only; price_cents stays billed (#455) */
  price_display_mode?: 'inclusive' | 'exclusive' | string | null;
  tax_rate_percent?: number | null;
  /** Unit cents for UI when exclusive mode; omit → use price_cents */
  display_price_cents?: number | null;
  display_list_price_cents?: number | null;
}

/** Kitchen / bar prep station (owner-defined; filters KDS by station). */
export interface KitchenStation {
  id: number;
  tenant_id: number;
  name: string;
  sort_order: number;
  display_route: 'kitchen' | 'bar';
}

export interface KitchenStationCreate {
  name: string;
  sort_order?: number;
  display_route?: 'kitchen' | 'bar';
}

export interface KitchenStationDefaults {
  default_kitchen_station_id: number | null;
  default_bar_station_id: number | null;
}

/** Waiter service-run checklist (#555) */
export interface ServiceRunStepDef {
  id?: number;
  tenant_id?: number;
  flow_id?: number;
  step_key: string;
  title: string;
  instruction: string;
  reminders: string[];
  optional: boolean;
  enabled: boolean;
  sort_order: number;
  trigger_hint?: string | null;
}

export interface ServiceRunFlow {
  id: number;
  tenant_id: number;
  name: string;
  enabled: boolean;
  sort_order: number;
  steps?: ServiceRunStepDef[];
  created_at?: string | null;
  updated_at?: string | null;
}

export interface ServiceRunSettings {
  service_run_enabled: boolean;
  service_run_default_flow_id: number | null;
  flows: ServiceRunFlow[];
}

export interface ServiceRunGuestStrip {
  customer_name: string | null;
  allergies_has: boolean;
  allergies_detail: string | null;
  vip_tier: string | null;
  reservation_id: number | null;
  loyalty_membership_id: number | null;
  source: string | null;
}

export interface ServiceRunStepEvent {
  id: number;
  table_id: number;
  order_id: number | null;
  flow_id: number | null;
  step_key: string;
  status: 'done' | 'skipped' | string;
  fulfilled_at: string | null;
  fulfilled_by_user_id: number | null;
  note: string | null;
}

export interface ServiceRunStepState extends ServiceRunStepDef {
  fulfillment: ServiceRunStepEvent | null;
  completed: boolean;
}

export interface ServiceRunState {
  enabled: boolean;
  table_id: number;
  order_id: number | null;
  visit_active: boolean;
  flow: ServiceRunFlow | null;
  steps: ServiceRunStepState[];
  current_step_key: string | null;
  guest: ServiceRunGuestStrip;
  override_flow_id?: number | null;
  last_event?: ServiceRunStepEvent;
}

/** Kitchen/bar wait-time SLA settings (#450): absolute or % of expected prep. */
export interface KitchenDisplaySettings {
  yellow_minutes: number;
  orange_minutes: number;
  red_minutes: number;
  sla_threshold_mode?: 'absolute' | 'percent_of_expected';
  sla_ticket_aggregation?: 'max_line' | 'sum' | 'primary_category';
  yellow_percent?: number;
  orange_percent?: number;
  red_percent?: number;
  expected_prep_by_category?: Record<string, number>;
  /** When true, later courses start held on KDS until fire (#511) */
  course_pacing_enabled?: boolean;
}

/** Delivery marketplace (Uber Eats / Glovo / Deliveroo-style) admin integration */
export interface DeliveryProviderCatalogRow {
  provider_key: string;
  display_name: string;
  configured?: boolean;
}

export interface DeliveryIntegrationPublic {
  id: number;
  tenant_id: number;
  provider_key: string;
  display_name: string;
  connection_status: string;
  enabled: boolean;
  external_store_id: string | null;
  credentials_configured: boolean;
  webhook_url_hint: string;
  webhook_ingest_token: string;
  last_test_at: string | null;
  last_test_ok: boolean | null;
  updated_at: string;
}

export interface DeliveryIntegrationUpsert {
  provider_key: string;
  enabled: boolean;
  external_store_id?: string | null;
  credentials?: Record<string, unknown> | null;
}

export interface DeliveryCatalogMappingRow {
  id?: number;
  external_item_id: string;
  product_id: number | null;
  notes?: string | null;
}

export interface DeliveryIntegrationEventRow {
  id: number;
  event_type: string;
  summary: string | null;
  detail: Record<string, unknown> | null;
  success: boolean;
  error_message: string | null;
  created_at: string | null;
}

/** Marketing — Meta / future networks (Settings → Social posts) */
export interface SocialChannelInfo {
  key: string;
  label: string;
}

export interface SocialCatalogRow {
  provider_key: string;
  display_name: string;
  channels: SocialChannelInfo[];
}

export interface SocialConnectionPublic {
  provider_key: string;
  connection_status: string;
  meta_page_name: string | null;
  instagram_configured: boolean;
}

export interface SocialPostTargetPublic {
  channel_key: string;
  status: string;
  external_id: string | null;
  error_message: string | null;
}

export interface SocialPostPublic {
  id: number;
  caption: string;
  image_url: string;
  schedule_at: string;
  status: string;
  error_message: string | null;
  created_at: string;
  targets: SocialPostTargetPublic[];
}

export type NewsletterAudienceSource = 'billing_customers' | 'reservations' | 'both';

export interface NewsletterAudienceResponse {
  billing_customers: number;
  reservations: number;
  both: number;
  sample_emails: string[];
}

export interface NewsletterCampaignPublic {
  id: number;
  subject: string;
  audience_source: string;
  status: string;
  schedule_at: string;
  recipient_count: number;
  sent_count: number;
  failed_count: number;
  open_count: number;
  click_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

/** Product customization question (e.g. meat doneness, spice 1–10, multi toppings) */
export interface ProductBulkImportPreviewRow {
  row_index: number;
  name: string;
  price_cents: number | null;
  cost_cents?: number | null;
  category?: string | null;
  subcategory?: string | null;
  description?: string | null;
  ingredients?: string | null;
  valid: boolean;
  errors: string[];
  action: string;
  existing_product_id?: number | null;
}

export interface ProductBulkImportPreviewResponse {
  items: ProductBulkImportPreviewRow[];
  summary: {
    total: number;
    valid: number;
    invalid: number;
    create: number;
    update: number;
  };
}

export interface ProductBulkImportConfirmResult {
  created: number;
  updated: number;
  skipped: number;
  product_ids: number[];
}

export type ProductBulkPriceRounding =
  | 'none'
  | 'ending_95'
  | 'ending_99'
  | 'ending_00'
  | 'step_10'
  | 'step_50';

export interface ProductBulkPriceAdjustRequest {
  percent: number;
  rounding: ProductBulkPriceRounding;
  product_ids?: number[] | null;
}

export interface ProductBulkPriceAdjustRow {
  product_id: number;
  name: string;
  old_price_cents: number;
  new_price_cents: number;
  changed: boolean;
  skipped: boolean;
  skip_reason?: string | null;
}

export interface ProductBulkPriceAdjustPreview {
  items: ProductBulkPriceAdjustRow[];
  summary: {
    total: number;
    changed: number;
    skipped: number;
  };
}

export interface ProductBulkPriceAdjustResult {
  updated: number;
  skipped: number;
  product_ids: number[];
}

/** Tables / billing-customers / historical-orders CSV migration import (#467 / #589). */
export interface MigrationCsvPreviewRow {
  row_index: number;
  name: string;
  valid: boolean;
  errors: string[];
  action: string;
  seat_count?: number | null;
  floor_name?: string | null;
  floor_will_create?: boolean;
  existing_table_id?: number | null;
  company_name?: string | null;
  tax_id?: string | null;
  email?: string | null;
  phone?: string | null;
  address?: string | null;
  birth_date?: string | null;
  match_key?: string | null;
  existing_customer_id?: number | null;
  floor_id?: number | null;
  external_ref?: string | null;
  ordered_at?: string | null;
  table_name?: string | null;
  customer_name?: string | null;
  payment_method?: string | null;
  line_count?: number | null;
  lines_total_cents?: number | null;
  existing_order_id?: number | null;
}

export interface MigrationCsvPreviewResponse {
  items: MigrationCsvPreviewRow[];
  summary: {
    total: number;
    valid: number;
    invalid: number;
    create: number;
    update: number;
    skip?: number;
    floors_to_create?: number;
    match_mode?: string;
  };
}

export interface MigrationCsvConfirmResult {
  created: number;
  updated: number;
  skipped: number;
  floors_created?: number;
  table_ids?: number[];
  customer_ids?: number[];
  order_ids?: number[];
}

/** Choice option: plain label, or label + per-option price delta in cents (#451). */
export type ProductChoiceOption =
  | string
  | { label: string; price_delta_cents?: number };

export interface ProductQuestion {
  id: number;
  type: 'choice' | 'scale' | 'text';
  label: string;
  options?:
    | ProductChoiceOption[]
    | { min: number; max: number }
    | { choices: ProductChoiceOption[]; multi?: boolean }
    | null;
  /** True when choice options use multi-select ({ choices, multi: true }) */
  multi?: boolean;
  required?: boolean;
  sort_order?: number;
}

/** Staff list/create response (sort order + required always set). */
export type ProductQuestionStaff = Omit<ProductQuestion, 'sort_order' | 'required'> & {
  sort_order: number;
  required: boolean;
  multi?: boolean;
};

export interface ProductQuestionCreatePayload {
  type: 'choice' | 'scale' | 'text';
  label: string;
  options?:
    | ProductChoiceOption[]
    | { min: number; max: number }
    | { choices: ProductChoiceOption[]; multi?: boolean }
    | null;
  sort_order?: number;
  required?: boolean;
}

export interface ProductQuestionUpdatePayload {
  type?: 'choice' | 'scale' | 'text';
  label?: string;
  options?:
    | ProductChoiceOption[]
    | { min: number; max: number }
    | { choices: ProductChoiceOption[]; multi?: boolean }
    | null;
  sort_order?: number;
  required?: boolean;
}

export interface CatalogCategories {
  [category: string]: string[]; // category -> list of subcategories
}

/** Visual-only floor décor (walls/plants); not seats or orderable (#524). */
export interface FloorDecoration {
  id: string;
  kind: 'wall' | 'plant';
  x: number;
  y: number;
  width: number;
  height: number;
  rotation: number;
}

export interface Floor {
  id?: number;
  name: string;
  sort_order: number;
  tenant_id?: number;
  default_waiter_id?: number | null;
  default_waiter_name?: string | null;
  /** When false, floor is hidden from public booking zone list */
  is_active?: boolean;
  /** indoor | outdoor | any */
  seating_zone?: string;
  /** Optional terrace/floor surcharge % (0 = off) (#482) */
  surcharge_percent?: number;
  /** Non-table décor for orientation on layout + waiter floor (#524) */
  decorations?: FloorDecoration[];
}

export interface Table {
  id?: number;
  name: string;
  token?: string;
  tenant_id?: number;
  floor_id?: number;
  x_position?: number;
  y_position?: number;
  rotation?: number;
  shape?: 'rectangle' | 'circle' | 'oval' | 'booth' | 'bar';
  width?: number;
  height?: number;
  seat_count?: number;
  // Table session and PIN security
  order_pin?: string | null;
  is_active?: boolean;
  active_order_id?: number | null;
  activated_at?: string | null;
  // Waiter assignment
  assigned_waiter_id?: number | null;
  assigned_waiter_name?: string | null;
  effective_waiter_id?: number | null;
  effective_waiter_name?: string | null;
  /** Set when this table is part of a joined group */
  table_group_id?: number | null;
  group_member_ids?: number[] | null;
  group_seat_total?: number | null;
}

export interface TableActivateResponse {
  id: number;
  name: string;
  pin: string;
  is_active: boolean;
  active_order_id: number;
  activated_at: string | null;
}

export interface TableCloseResponse {
  id: number;
  name: string;
  is_active: boolean;
  message: string;
}

export interface UpcomingReservationOnTable {
  reservation_id: number;
  reservation_time: string;
  customer_name: string;
}

export type TableOperationalStatus =
  | 'available'
  | 'reserved'
  | 'occupied'
  | 'open_order'
  | 'ready_to_serve';

/** Payment/collection indicator for floor chip; separate from operational_status (service fill). */
export type TablePaymentStatus = 'none' | 'pending' | 'paid';

export interface CanvasTable extends Table {
  status?: 'available' | 'occupied' | 'reserved';
  /** Finer state for floor canvas (order pipeline vs seated without order). From GET /tables/with-status. */
  operational_status?: TableOperationalStatus;
  /** Bill/payment vs paid chip; does not drive table fill color. */
  payment_status?: TablePaymentStatus;
  assigned_waiter_id?: number | null;
  assigned_waiter_name?: string | null;
  effective_waiter_id?: number | null;
  effective_waiter_name?: string | null;
  upcoming_reservation?: UpcomingReservationOnTable | null;
}

export interface OverbookingSlot {
  reservation_time: string;
  total_seats: number;
  total_tables: number;
  reserved_guests: number;
  reserved_parties: number;
  over_seats: boolean;
  over_tables: boolean;
}

export interface OverbookingReport {
  date: string;
  total_seats: number;
  total_tables: number;
  slots: OverbookingSlot[];
}

export type ReservationStatus = 'booked' | 'seated' | 'finished' | 'cancelled' | 'no_show';

export interface Reservation {
  id: number;
  tenant_id: number;
  customer_name: string;
  customer_phone: string;
  customer_email?: string | null;
  reservation_date: string;
  reservation_time: string;
  party_size: number;
  status: ReservationStatus;
  table_id?: number | null;
  table_name?: string | null;
  seated_at?: string | null;
  token?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  client_notes?: string | null;
  customer_notes?: string | null;
  owner_notes?: string | null;
  delay_notice?: string | null;
  service_type?: string | null;
  seating_preference?: string | null;
  allergies_has?: boolean;
  allergies_detail?: string | null;
  preferred_floor_id?: number | null;
  preferred_floor_name?: string | null;
  /** Month 1–12 (no year); optional guest birthday */
  guest_birthday_month?: number | null;
  guest_birthday_day?: number | null;
  guest_birthday_marketing_consent?: boolean;
  /** Present only for staff responses */
  client_ip?: string | null;
  client_user_agent?: string | null;
  client_fingerprint?: string | null;
  client_screen_width?: number | null;
  client_screen_height?: number | null;
}

export interface ReservationCreate {
  tenant_id?: number;
  customer_name: string;
  customer_phone: string;
  customer_email?: string | null;
  reservation_date: string;
  reservation_time: string;
  party_size: number;
  client_notes?: string | null;
  customer_notes?: string | null;
  client_fingerprint?: string | null;
  client_screen_width?: number | null;
  client_screen_height?: number | null;
  service_type?: string | null;
  seating_preference?: string | null;
  allergies_has?: boolean | null;
  allergies_detail?: string | null;
  preferred_floor_id?: number | null;
  guest_birthday_month?: number | null;
  guest_birthday_day?: number | null;
  guest_birthday_marketing_consent?: boolean | null;
  sms_marketing_consent?: boolean | null;
}

export interface ReservationUpdate {
  customer_name?: string;
  customer_phone?: string;
  customer_email?: string | null;
  reservation_date?: string;
  reservation_time?: string;
  party_size?: number;
  client_notes?: string | null;
  customer_notes?: string | null;
  owner_notes?: string | null;
  delay_notice?: string | null;
  service_type?: string | null;
  seating_preference?: string | null;
  allergies_has?: boolean | null;
  allergies_detail?: string | null;
  preferred_floor_id?: number | null;
  guest_birthday_month?: number | null;
  guest_birthday_day?: number | null;
  guest_birthday_marketing_consent?: boolean | null;
  sms_marketing_consent?: boolean | null;
}

/** Public update by token: delay notice, reservation notes, customer notes. */
export interface PublicReservationUpdate {
  delay_notice?: string | null;
  client_notes?: string | null;
  customer_notes?: string | null;
}

export type WaitingListStatus = 'waiting' | 'notified' | 'seated' | 'cancelled' | 'no_show';

export interface WaitingListEntry {
  id: number;
  tenant_id: number;
  customer_name: string;
  customer_phone: string | null;
  customer_email?: string | null;
  party_size: number;
  status: WaitingListStatus;
  notify_whatsapp?: boolean;
  notify_email?: boolean;
  notified_at: string | null;
  /** Host calendar day YYYY-MM-DD; null = same-day walk-in (#579). */
  preferred_date?: string | null;
  /** Set when status is seated (#561). */
  table_id?: number | null;
  seated_at?: string | null;
  created_at: string | null;
  updated_at: string | null;
  deleted_at?: string | null;
  deleted_by_user_id?: number | null;
  client_ip?: string | null;
  client_user_agent?: string | null;
}

export interface WaitingListEntryCreate {
  customer_name: string;
  customer_phone?: string | null;
  customer_email?: string | null;
  party_size: number;
  notify_whatsapp?: boolean;
  notify_email?: boolean;
  /** Optional YYYY-MM-DD for multi-day host calendar (#579). */
  preferred_date?: string | null;
  tenant_id?: number;
}

/** GET /reservations/host-calendar — multi-day bookings + waitlist (#579). */
export interface HostCalendarDay {
  date: string;
  is_today: boolean;
  reservations: Reservation[];
  waitlist: WaitingListEntry[];
}

export interface HostCalendarResponse {
  from_date: string;
  to_date: string;
  today: string;
  days: HostCalendarDay[];
}

export interface WaitingListNotifyResult {
  entry: WaitingListEntry;
  email_sent: boolean;
  whatsapp_sent: boolean;
  marked_only: boolean;
}

/** Structured pizza-style modifiers (remove / add / substitute); optional with product questions */
export interface OrderLineModifiers {
  remove?: string[];
  add?: string[];
  substitute?: { from: string; to: string }[];
}

export interface OrderItem {
  id?: number;
  product_id?: number | null;
  product_name: string;
  quantity: number;
  price_cents: number;
  cost_cents?: number | null;
  notes?: string;
  /** Answers to product questions: { question_id: value } */
  customization_answers?: Record<string, string | number | string[]> | null;
  /** Snapshot "Label: value · …" at order time */
  customization_summary?: string | null;
  line_modifiers?: OrderLineModifiers | null;
  /** Human-readable remove/add/sub snapshot for kitchen and invoices */
  line_modifiers_summary?: string | null;
  status?: string;  // pending, preparing, ready, delivered, cancelled
  /** When status/held last changed (ISO); used for strip waiting age (#546). */
  status_updated_at?: string | null;
  removed_by_customer?: boolean;
  removed_at?: string;
  removed_reason?: string;
  tax_id?: number | null;
  tax_rate_percent?: number | null;
  tax_amount_cents?: number | null;
  /** Product category for kitchen/bar display filtering: "Beverages", "Main Course", etc. */
  category?: string | null;
  /** Resolved expected prep minutes (product override or category default) for kitchen SLA */
  expected_prep_minutes?: number | null;
  /** Resolved prep station for KDS (after product mapping and tenant defaults) */
  kitchen_station_id?: number | null;
  kitchen_station_name?: string | null;
  /** Which display route this line belongs to: kitchen (/kitchen), bar (/bar), or none (skip KDS) */
  kitchen_station_route?: string | null;
  /** Ready-made line: hidden from kitchen/bar displays (#454) */
  skip_kitchen?: boolean;
  /** Serving course 1-9 for KDS pacing (#511) */
  course?: number;
  /** Staged on KDS until fire (#511) */
  held?: boolean;
}

/** Server-issued fiscal invoice metadata (VeriFactu preparation). */
export interface FiscalInvoicePublic {
  id: number;
  order_id: number;
  /** Set when this alta is scoped to one payment leg (#443 F). */
  order_payment_id?: number | null;
  series: string;
  doc_number: number;
  full_number: string;
  mode: string;
  status: string;
  record_type?: string;
  issued_at: string | null;
  verification_qr_content: string;
  verification_text: string;
  previous_hash?: string;
  record_hash?: string;
  amount_cents?: number;
  submission_status?: string;
  sandbox_submitted_at?: string | null;
  cancels_fiscal_invoice_id?: number | null;
}

/** Unallocated lines grouped by guest browser session (#443 D). */
export interface OrderGuestSessionGroup {
  guest_session_id: string | null;
  order_item_ids: number[];
  amount_cents: number;
  item_count: number;
}

/** German TSE transaction metadata (KassenSichV preparation — not a certification claim). */
export interface TseTransactionPublic {
  id: number;
  order_id: number;
  process_type: string;
  mode: string;
  tse_serial: string;
  signature_counter: number;
  signature_value: string;
  qr_content: string;
  process_data?: string;
  transaction_number: number;
  certificate_serial?: string;
  time_start: string | null;
  time_end: string | null;
  amount_cents: number;
  submission_status?: string;
  disclaimer?: string;
}

/** Billing customer for Factura (tax invoice) */
export interface BillingCustomer {
  id: number;
  name: string;
  company_name?: string | null;
  tax_id?: string | null;
  address?: string | null;
  email?: string | null;
  phone?: string | null;
  /** ISO date YYYY-MM-DD; optional CRM / occasions */
  birth_date?: string | null;
  created_at: string;
  /** Present when listing group-shared customers from another location */
  tenant_id?: number;
  is_shared?: boolean;
}

export interface RestaurantGroupMember {
  tenant_id: number;
  tenant_name: string;
  joined_at: string;
  is_current: boolean;
  is_hub?: boolean;
}

export interface RestaurantGroup {
  id: number;
  name: string;
  join_code: string;
  share_products: boolean;
  share_customers: boolean;
  hub_tenant_id?: number | null;
  is_hub?: boolean;
  created_at: string;
  members: RestaurantGroupMember[];
}

export interface HubFulfillment {
  id: number;
  group_id: number;
  order_id: number;
  branch_tenant_id: number;
  hub_tenant_id: number;
  status: 'requested' | 'preparing' | 'prepared_at_hq' | 'cancelled' | string;
  notes?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  prepared_at?: string | null;
  created_by_user_id?: number | null;
  prepared_by_user_id?: number | null;
  order_status?: string;
  order_customer_name?: string | null;
}

/** One split-bill payment leg (#318). */
export interface OrderPaymentLeg {
  id: number;
  order_id: number;
  amount_cents: number;
  payment_method: string;
  payer_label?: string | null;
  tip_amount_cents?: number | null;
  paid_by_user_id?: number | null;
  paid_at?: string | null;
  voided_at?: string | null;
  note?: string | null;
  /** Present when this leg was recorded as split-by-line (#331). */
  order_item_ids?: number[];
}

/** Append-only order change audit row (#473). */
export interface OrderChangeEvent {
  id: number;
  order_id: number;
  actor_user_id: number | null;
  actor_name?: string | null;
  action: string;
  summary: string;
  payload?: Record<string, unknown> | null;
  created_at: string | null;
}

/** Owner/admin security & floor activity row. */
export interface TenantActivityEvent {
  id: number;
  actor_user_id: number | null;
  actor_name?: string | null;
  action: string;
  summary: string;
  payload?: Record<string, unknown> | null;
  created_at: string | null;
}

export interface Order {
  id: number;
  table_name: string;
  table_id?: number | null;
  table_token?: string | null;
  status: string;
  notes?: string;
  session_id?: string;
  customer_name?: string;
  /** Guest email from customer display (#434). */
  invoice_email?: string | null;
  invoice_email_sent_at?: string | null;
  billing_customer_id?: number | null;
  billing_customer?: BillingCustomer | null;
  created_at: string;
  items: OrderItem[];
  total_cents: number;
  /** Sum of active line items (excludes tip); same as total_cents when no tip */
  subtotal_cents?: number;
  /** Satisfecho Delivery fee snapshot included in total_cents / amount_due (#455) */
  delivery_fee_cents?: number | null;
  /** Floor/terrace surcharge included in total_cents / amount_due (#482) */
  floor_surcharge_cents?: number | null;
  /** Floor surcharge percent snapshotted at mark-paid; live floor % while unpaid (#482) */
  floor_surcharge_percent?: number | null;
  loyalty_membership_id?: number | null;
  loyalty_discount_cents?: number;
  loyalty_units_redeemed?: number;
  tip_percent_applied?: number | null;
  tip_amount_cents?: number | null;
  tip_attributed_user_id?: number | null;
  removed_items_count?: number;
  paid_at?: string | null;
  payment_method?: string | null;
  /** Split-bill reconciliation (#318) */
  amount_due_cents?: number;
  amount_paid_cents?: number;
  amount_remaining_cents?: number;
  payments?: OrderPaymentLeg[];
  /** Guest-session split groups (#443 D) */
  guest_sessions?: OrderGuestSessionGroup[];
  /** Waiter marked urgent — guest waiting (kitchen/bar). */
  staff_urgent?: boolean;
  /** When set, joined tables label e.g. "T1 + T2" for staff context */
  table_group_label?: string | null;
  /** table | satisfecho_delivery | marketplace */
  order_channel?: string | null;
  delivery_address?: string | null;
  customer_phone?: string | null;
  courier_user_id?: number | null;
  delivery_latitude?: number | null;
  delivery_longitude?: number | null;
  restaurant_latitude?: number | null;
  restaurant_longitude?: number | null;
  delivery_integration_id?: number | null;
  external_order_ref?: string | null;
  hub_fulfillment?: HubFulfillment | null;
  can_request_hub_fulfillment?: boolean;
}

/** Staff create first-party Satisfecho Delivery order (no table). */
export interface SatisfechoDeliveryOrderCreate {
  items: OrderItemCreate[];
  delivery_address: string;
  customer_phone?: string | null;
  customer_name?: string | null;
  notes?: string | null;
  courier_user_id?: number | null;
}

export interface OrderDeliveryUpdate {
  delivery_address?: string | null;
  customer_phone?: string | null;
  customer_name?: string | null;
  notes?: string | null;
  courier_user_id?: number | null;
  delivery_latitude?: number | null;
  delivery_longitude?: number | null;
}

export interface SatisfechoDeliveryOrderResponse {
  id: number;
  status?: string;
  order_channel: string;
  delivery_address: string | null;
  customer_phone: string | null;
  customer_name: string | null;
  notes?: string | null;
  courier_user_id: number | null;
  delivery_latitude?: number | null;
  delivery_longitude?: number | null;
  table_id?: number | null;
  created_at?: string | null;
}

/** Public guest Satisfecho Delivery create (no auth). */
export interface PublicSatisfechoDeliveryOrderCreate {
  items: OrderItemCreate[];
  delivery_address: string;
  customer_phone: string;
  customer_name?: string | null;
  notes?: string | null;
  postal_code?: string | null;
  delivery_latitude?: number | null;
  delivery_longitude?: number | null;
}

export interface PublicSatisfechoDeliveryOrderResponse {
  id: number;
  status: string;
  order_channel: string;
  delivery_address: string | null;
  customer_phone: string | null;
  customer_name: string | null;
  notes?: string | null;
  table_id: number | null;
  subtotal_cents?: number;
  delivery_fee_cents?: number;
  total_cents: number;
  public_order_token: string;
  stripe_publishable_key?: string | null;
  revolut_configured: boolean;
  stripe_crypto_configured?: boolean;
  created_at?: string | null;
}

export interface PublicSatisfechoDeliveryConfig {
  delivery_fee_cents: number;
  delivery_radius_meters: number | null;
  postal_codes_required: boolean;
  postal_codes: string[];
  restaurant_latitude: number | null;
  restaurant_longitude: number | null;
  currency_code?: string | null;
  currency?: string | null;
  /** inclusive | exclusive — unit labels; cart stays tax-inclusive (#455) */
  price_display_mode?: 'inclusive' | 'exclusive' | string | null;
}

export interface PublicDeliveryTrackStatus {
  order_id: number;
  tenant_id: number;
  tenant_name?: string | null;
  status:
    | 'awaiting_payment'
    | 'received'
    | 'preparing'
    | 'out_for_delivery'
    | 'delivered'
    | 'cancelled'
    | string;
  order_status: string;
  paid: boolean;
  delivery_address?: string | null;
  subtotal_cents: number;
  delivery_fee_cents: number;
  total_cents: number;
  created_at?: string | null;
  updated_hint?: string | null;
}

export interface MenuResponse {
  table_name: string;
  table_id: number;
  tenant_id: number;
  tenant_name: string;
  tenant_logo?: string | null;
  tenant_description?: string | null;
  tenant_phone?: string | null;
  tenant_whatsapp?: string | null;
  tenant_address?: string | null;
  tenant_website?: string | null;
  tenant_currency?: string | null;
  tenant_currency_code?: string | null;
  tenant_stripe_publishable_key?: string | null;
  tenant_revolut_configured?: boolean;
  tenant_stripe_crypto_configured?: boolean;
  tenant_immediate_payment_required?: boolean;
  tenant_public_background_color?: string | null;
  tenant_public_primary_color?: string | null;
  tenant_header_background_filename?: string | null;
  /** inclusive | exclusive — unit price labels; cart totals stay inclusive (#455) */
  price_display_mode?: 'inclusive' | 'exclusive' | string | null;
  // Table session status
  table_is_active?: boolean;
  table_requires_pin?: boolean;
  active_order_id?: number | null;
  /** When true, draft cart is shared across devices on this table token (#349). */
  table_shared_cart?: boolean;
  /** Present when request used a valid staff_access token with embedded waiter id. */
  staff_display_name?: string | null;
  products: Product[];
}

export interface TableCartLine {
  line_id: string;
  session_id: string;
  customer_name?: string | null;
  product_id: number;
  product_name: string;
  price_cents: number;
  quantity: number;
  notes?: string | null;
  source?: string | null;
  customization_answers?: Record<string, string | number | string[]> | null;
}

export interface TableCartResponse {
  shared: boolean;
  items: TableCartLine[];
  updated_at?: string;
  reason?: string;
}

/** Tax (IVA) rate with validity period */
export interface Tax {
  id: number;
  tenant_id: number;
  name: string;
  rate_percent: number;
  valid_from: string;
  valid_to: string | null;
  created_at?: string;
}

/** Owner/admin setup checklist (#463). */
export interface OnboardingChecklistItem {
  id: string;
  critical: boolean;
  done: boolean;
  link: string;
  meta?: Record<string, unknown>;
}

export interface OnboardingChecklist {
  dismissed: boolean;
  dismissed_at?: string | null;
  all_critical_done: boolean;
  show_on_home: boolean;
  cash_only_payments_ack?: boolean;
  items: OnboardingChecklistItem[];
}

export interface TenantSettings {
  id?: number;
  name: string;
  business_type?: string | null;
  description?: string | null;
  phone?: string | null;
  whatsapp?: string | null;
  email?: string | null;
  address?: string | null;
  city?: string | null;
  public_slug?: string | null;
  /** Optional BYOD hostname (e.g. menu.restaurant.com); unset = platform host + public_slug only (#570). */
  custom_domain?: string | null;
  /** none | pending | verified (#574 ownership proof). */
  custom_domain_status?: 'none' | 'pending' | 'verified' | string | null;
  custom_domain_challenge?: string | null;
  custom_domain_txt_name?: string | null;
  custom_domain_http_path?: string | null;
  custom_domain_verified_at?: string | null;
  /** menu_first (default) | storefront (#595). */
  public_layout_template?: 'menu_first' | 'storefront' | string | null;
  storefront_nav_about?: boolean;
  storefront_nav_book?: boolean;
  storefront_nav_waitlist?: boolean;
  website?: string | null;
  tax_id?: string | null;
  cif?: string | null;
  /** Spanish labour: Código Cuenta de Cotización (optional; registro horario export). */
  ccc?: string | null;
  default_tax_id?: number | null;
  /** inclusive (default) | exclusive — how unit prices are shown; billing stays inclusive (#455) */
  price_display_mode?: 'inclusive' | 'exclusive' | string | null;
  /** dashboard (default) | tables_canvas | waiter_floor — staff login / brand home (#510/#523) */
  staff_home_mode?: 'dashboard' | 'tables_canvas' | 'waiter_floor' | string | null;
  /** Waiter floor table detail: recent order history rows (#547). 0-20; default 5; 0 hides. */
  waiter_floor_recent_orders_limit?: number | null;
  /** Billing customer CSV upsert key order (#467). Default email_then_tax_id. */
  billing_customer_import_match?: 'email_then_tax_id' | 'tax_id_then_email' | string | null;
  logo_filename?: string | null;
  header_background_filename?: string | null;
  opening_hours?: string | null;
  immediate_payment_required?: boolean;
  /** When true, all tenant staff must enable TOTP (#481). Default false. */
  require_staff_otp?: boolean;
  /** Block unpaid close / soft-delete / complete when on (#465). Default false. */
  strict_must_pay_to_close?: boolean;
  strict_must_pay_dine_in?: boolean;
  strict_must_pay_takeaway?: boolean;
  strict_must_pay_delivery?: boolean;
  strict_must_pay_allow_override?: boolean;
  /** Warehouse ship/adjust may go below zero when true (#588). Default false. */
  inventory_allow_negative_stock?: boolean;
  currency?: string | null;
  currency_code?: string | null;
  default_language?: string | null;
  timezone?: string | null;
  /** ISO 3166-1 alpha-2 (e.g. ES, IN); optional, improves contract template suggestions */
  country_code?: string | null;
  stripe_secret_key?: string | null;
  stripe_publishable_key?: string | null;
  /** Stripe Dashboard webhook signing secret (whsec_…); leave blank to keep (#596). */
  stripe_webhook_secret?: string | null;
  /** When true, guest menu/delivery may offer Stripe stablecoin (crypto) pay (#439). */
  stripe_crypto_enabled?: boolean;
  revolut_merchant_secret?: string | null;
  /** Revolut Merchant webhook signing secret; leave blank to keep (#596). */
  revolut_webhook_secret?: string | null;
  /** Owner checklist (#463): cash-only OK without Stripe/Revolut. */
  cash_only_payments_ack?: boolean;
  logo_size_bytes?: number | null;
  logo_size_formatted?: string | null;
  /** Staff clock QR is configured (no secret exposed). */
  clock_qr_active?: boolean;
  /** True when the server can return the plain token again (encrypted copy stored). */
  clock_qr_downloadable?: boolean;
  /** When clock QR is on, require GPS near venue coordinates for clock actions. */
  clock_qr_location_verify?: boolean;
  // Location verification settings
  latitude?: number | null;
  longitude?: number | null;
  location_radius_meters?: number | null;
  location_check_enabled?: boolean;
  delivery_fee_cents?: number | null;
  /** Max delivery distance from restaurant lat/lng; null/0 = no radius check */
  delivery_radius_meters?: number | null;
  /** JSON array string of allowed postal codes, or empty to clear */
  delivery_postal_codes?: string | null;
  /** Auto-assign least-busy courier when Satisfecho Delivery has no courier (#593) */
  delivery_auto_assign_enabled?: boolean | null;
  // Per-tenant SMTP / email (optional; fallback to global config)
  smtp_host?: string | null;
  smtp_port?: number | null;
  smtp_use_tls?: boolean | null;
  smtp_user?: string | null;
  smtp_password?: string | null;
  /** Twilio ContentSid (HX…) for Meta-approved reservation reminders (#598). */
  whatsapp_content_sid?: string | null;
  whatsapp_twilio_account_sid?: string | null;
  whatsapp_twilio_from?: string | null;
  /** Write-only; leave blank to keep. */
  whatsapp_twilio_auth_token?: string | null;
  whatsapp_twilio_auth_token_set?: boolean;
  email_from?: string | null;
  email_from_name?: string | null;
  /** Plain-text subject/body with {{placeholders}} for reservation confirmations */
  reservation_confirmation_email_subject?: string | null;
  reservation_confirmation_email_body?: string | null;
  /** Background color for public-facing pages (hex, e.g. #1E22AA for RAL5002 Azul). */
  public_google_review_url?: string | null;
  public_background_color?: string | null;
  /** Primary CTA / button colour on public pages (hex). */
  public_primary_color?: string | null;
  /** Reservation options (pre-payment, policies, reminders) */
  reservation_prepayment_cents?: number | null;
  reservation_prepayment_text?: string | null;
  reservation_cancellation_policy?: string | null;
  reservation_arrival_tolerance_minutes?: number | null;
  /** Average seated session length (minutes); null = same-day block without turn window */
  reservation_average_table_turn_minutes?: number | null;
  /** Minutes between bookable start times on public grid; null = 15 */
  reservation_slot_minutes?: number | null;
  /** Cap total guests per time slot (min with physical pool); null = no extra cap */
  reservation_max_guests_per_slot?: number | null;
  /** Tables kept out of the reservation pool for walk-ins (smallest tables first) */
  reservation_walk_in_tables_reserved?: number | null;
  reservation_dress_code?: string | null;
  reservation_reminder_24h_enabled?: boolean | null;
  reservation_reminder_2h_enabled?: boolean | null;
  /** LiveKit reservation voice/chat agent master toggle (#466); default off. */
  reservation_agent_enabled?: boolean | null;
  reservation_agent_chat_enabled?: boolean | null;
  reservation_agent_voice_enabled?: boolean | null;
  /** Read-only: platform LiveKit credentials present (no secrets). */
  reservation_agent_platform_configured?: boolean | null;
  /** Read-only: env allowlist empty or includes this tenant. */
  reservation_agent_platform_allowlisted?: boolean | null;
  /** Post-visit thank-you email with feedback/Google review link (#462); default off. */
  post_visit_thank_you_email_enabled?: boolean | null;
  /** Daily owner digest email (#464); default off. */
  daily_owner_digest_enabled?: boolean | null;
  /** Local send time HH:MM (default 07:00). */
  daily_owner_digest_send_time?: string | null;
  daily_owner_digest_include_unpaid?: boolean | null;
  daily_owner_digest_include_low_stock?: boolean | null;
  /** Comma-separated extra recipient addresses. */
  daily_owner_digest_extra_emails?: string | null;
  /** Worker-managed last send calendar day (ISO date); read-only. */
  daily_owner_digest_last_sent_on?: string | null;
  /** Guest birthday on reservations: show field on public book (default true). */
  guest_birthday_capture_enabled?: boolean | null;
  /** Allow marketing use of birthday data (default false = capture-only). */
  guest_birthday_marketing_enabled?: boolean | null;
  /** GDPR consent copy shown when marketing is enabled. */
  guest_birthday_consent_text?: string | null;
  /** SMS marketing / win-back (#592); default off. */
  sms_marketing_enabled?: boolean | null;
  sms_win_back_enabled?: boolean | null;
  sms_win_back_days?: number | null;
  sms_consent_text?: string | null;
  sms_twilio_from?: string | null;
  /** Public careers / Trabaja con nosotros (#447). */
  careers_enabled?: boolean | null;
  careers_why_text?: string | null;
  careers_retention_days?: number | null;
  public_google_maps_url?: string | null;
  public_openstreetmap_url?: string | null;
  public_terms_of_service_url?: string | null;
  public_privacy_policy_url?: string | null;
  /** Up to 4 tip percentages for POS checkout; empty array disables tips; omit/null = default 5/10/15/20 */
  tip_preset_percents?: number[] | null;
  /** VAT rate 0–100 on tip for invoice breakdown (tax-inclusive tip) */
  tip_tax_rate_percent?: number | null;
  /** POS checkout: preset % buttons vs card overpayment difference */
  tip_entry_mode?: 'preset' | 'overpayment' | string | null;
  /** Cash control (#471): when true (default), only owner/admin may unmark paid (legacy mirror). */
  unmark_paid_managers_only?: boolean | null;
  /** Roles allowed to unmark paid (#471 Access rights), e.g. owner, admin, waiter. */
  unmark_paid_roles?: string[] | null;
  /** Report integrity (#472): when true (default), only owner may soft-delete paid/completed orders. */
  delete_paid_orders_owner_only?: boolean | null;
  /** Resolved flags for staff UI modules (GET always expands defaults). */
  ui_modules?: Partial<Record<TenantUiModuleKey, boolean>> | null;
  /** Spain-oriented fiscal invoicing (VeriFactu preparation): off | test | live */
  fiscal_mode?: 'off' | 'test' | 'live' | string | null;
  fiscal_invoice_series?: string | null;
  fiscal_aeat_api_secret?: string | null;
  /**
   * Pre-cuenta / guest bill (non-fiscal) print disclaimer (#475).
   * auto = on when country_code or fiscal_country is ES; on = always; off = never.
   */
  precuenta_print_disclaimer_mode?: 'auto' | 'on' | 'off' | string | null;
  /** Thermal ESC/POS paper width in mm for LAN agent (58 or 80). */
  thermal_paper_mm?: 58 | 80 | number | null;
  /** escpos = kitchen thermal; plain = ASCII for office printers (HP ENVY). */
  thermal_print_protocol?: 'escpos' | 'plain' | string | null;
  /**
   * Guest bills/receipts: merge identical lines (same product, unit price, notes).
   * Default on (#650). Kitchen tickets stay unmerged.
   */
  receipt_merge_identical_items?: boolean | null;
  /** Kitchen/bar tickets: classic (default, long header) or compact (#674). */
  kitchen_ticket_layout?: 'classic' | 'compact' | string | null;
  /** Floor dish-ready alerts when kitchen marks ready (#496). Default on. */
  dish_ready_alert_enabled?: boolean | null;
  /** Sound preset: chime | bell | double */
  dish_ready_alert_sound?: 'chime' | 'bell' | 'double' | string | null;
  /** Allow Navigator.vibrate on dish-ready (browser-dependent). Default on. */
  dish_ready_alert_vibrate?: boolean | null;
  /**
   * When true, ready/pickup alerts go to all floor roles (#497).
   * Default false: assigned waiter + managers only (unassigned → managers only).
   */
  dish_ready_alert_broadcast?: boolean | null;
  /** Fiscal regime hint (e.g. DE, ES); independent of VeriFactu/TSE mode switches */
  fiscal_country?: string | null;
  /** Germany TSE / KassenSichV: off | test | live */
  tse_mode?: 'off' | 'test' | 'live' | string | null;
  tse_client_id?: string | null;
  tse_api_secret?: string | null;
  tse_serial_number?: string | null;
  /** Platform readiness for fiscal_mode=live (#468); no secrets. */
  fiscal_live_unlock?: boolean | null;
  fiscal_middleware_credentials_ready?: boolean | null;
  fiscal_live_platform_ready?: boolean | null;
  /** Platform readiness for tse_mode=live (#468); no secrets. */
  tse_live_unlock?: boolean | null;
  tse_provider_credentials_ready?: boolean | null;
  tse_live_platform_ready?: boolean | null;
}

export interface OrderItemCreate {
  product_id: number;
  quantity: number;
  notes?: string;
  source?: string; // "tenant_product" or "product" to distinguish between TenantProduct and legacy Product
  /** Answers: string | number | string[] (multi choice) per question id */
  customization_answers?: Record<string, string | number | string[]>;
  line_modifiers?: OrderLineModifiers;
}

export interface OrderCreate {
  items: OrderItemCreate[];
  notes?: string;
  session_id?: string;  // Session identifier for order isolation
  customer_name?: string;  // Optional customer name
  pin?: string;  // Required PIN for table ordering
  staff_access?: string;  // Staff link token: when valid, PIN is not required
  /** Staff edit modal: add lines to this order (requires staff_access). */
  target_order_id?: number | null;
  latitude?: number | null;  // Optional GPS latitude for location verification
  longitude?: number | null;  // Optional GPS longitude for location verification
}

export interface OrderHistoryItem {
  id: number;
  status: string;
  created_at: string;
  paid_at: string | null;
  items: { id: number; product_name: string; quantity: number; price_cents: number }[];
  total_cents: number;
}

/** Sales report payload from GET /reports/sales */
export interface SalesReport {
  from_date: string;
  to_date: string;
  summary: {
    total_revenue_cents: number;
    total_cost_cents?: number;
    total_profit_cents?: number;
    total_tips_cents?: number;
    total_orders: number;
    average_revenue_per_order_cents: number;
    daily: {
      date: string;
      revenue_cents: number;
      cost_cents?: number;
      profit_cents?: number;
      tips_cents?: number;
      order_count: number;
    }[];
  };
  by_product: { product_id: number; product_name: string; category?: string; quantity: number; revenue_cents: number; cost_cents?: number; profit_cents?: number }[];
  by_category: { category: string; quantity: number; revenue_cents: number; cost_cents?: number; profit_cents?: number }[];
  by_table: { table_name: string; revenue_cents: number; cost_cents?: number; profit_cents?: number; order_count: number }[];
  by_waiter: {
    waiter_name: string;
    revenue_cents: number;
    cost_cents?: number;
    profit_cents?: number;
    tips_cents?: number;
    order_count: number;
  }[];
  /** Paid amounts by payment method from order_payment legs (#470). */
  by_payment_method?: {
    payment_method: string;
    amount_cents: number;
    tips_cents?: number;
    order_count: number;
  }[];
  by_payment_method_daily?: {
    date: string;
    payment_method: string;
    amount_cents: number;
  }[];
  by_payment_method_and_category?: {
    payment_method: string;
    category: string;
    amount_cents: number;
  }[];
  by_payment_method_and_table?: {
    payment_method: string;
    table_name: string;
    amount_cents: number;
  }[];
  reservations?: {
    total: number;
    by_source: { source: string; count: number }[];
    by_status?: { status: string; count: number }[];
    overbooking_slots_count?: number;
  };
}

// Provider & Catalog Interfaces
export interface Provider {
  id?: number;
  tenant_id?: number | null; // If set, tenant-owned (personal) provider; only that tenant can add products
  name: string;
  url?: string | null;
  api_endpoint?: string | null;
  is_active?: boolean;
  created_at?: string;
  full_company_name?: string | null;
  address?: string | null;
  tax_number?: string | null;
  phone?: string | null;
  email?: string | null;
}

export interface ProviderCreate {
  name: string;
  url?: string | null;
  full_company_name?: string | null;
  address?: string | null;
  tax_number?: string | null;
  phone?: string | null;
  email?: string | null;
}

/** PATCH body for a personal (tenant-owned) provider in Settings. */
export interface PersonalProviderPatch {
  name?: string;
  url?: string | null;
  full_company_name?: string | null;
  address?: string | null;
  tax_number?: string | null;
  phone?: string | null;
  email?: string | null;
  is_active?: boolean;
}

export interface CatalogItem {
  id: number;
  name: string;
  description?: string | null;
  detailed_description?: string | null;
  category?: string | null;
  subcategory?: string | null;
  barcode?: string | null;
  brand?: string | null;
  image_url?: string | null;
  country?: string | null;
  region?: string | null;
  wine_style?: string | null;
  vintage?: number | null;
  winery?: string | null;
  grape_variety?: string | null;
  aromas?: string | null;
  elaboration?: string | null;
  providers: ProviderInfo[];
  min_price_cents?: number | null;
  max_price_cents?: number | null;
}

export interface ProviderInfo {
  provider_id: number;
  provider_name: string;
  provider_product_id?: number;
  price_cents?: number | null;
  image_url?: string | null;
  country?: string | null;
  region?: string | null;
  grape_variety?: string | null;
  volume_ml?: number | null;
  unit?: string | null;
}

export interface TenantProductUpdate {
  name?: string;
  price_cents?: number;
  cost_cents?: number | null;
  is_active?: boolean;
  available_from?: string | null;
  available_until?: string | null;
}

export interface TenantProduct {
  id?: number;
  tenant_id?: number;
  catalog_id: number;
  provider_product_id?: number | null;
  product_id?: number | null;
  name: string;
  price_cents: number;
  cost_cents?: number | null;
  image_filename?: string | null;
  ingredients?: string | null;
  is_active?: boolean;
  tax_id?: number | null; // Override default tax for this product
  available_from?: string | null;
  available_until?: string | null;
  catalog_name?: string | null;
  provider_info?: {
    provider_id: number;
    provider_name: string;
    provider_price_cents?: number | null;
  } | null;
}

@Injectable({
  providedIn: 'root'
})
export class ApiService {
  private http = inject(HttpClient);
  private language = inject(LanguageService);
  private platformId = inject(PLATFORM_ID);
  private apiUrl = environment.apiUrl;
  private wsUrl = environment.wsUrl;


  private userSubject = new BehaviorSubject<User | null>(null);
  /** Set true after the constructor's first `checkAuth()` completes (used to avoid duplicate `/users/me` on landing). */
  private authInitialCheckDone$ = new BehaviorSubject<boolean>(false);

  /** True when current user is owner and working plan was updated by someone else (show '*' in nav). */
  workingPlanHasUpdates = signal(false);

  private tenantUiModulesResolved = signal(false);
  /** Effective flags after GET /tenant/settings (defaults all true). */
  tenantUiModules = signal<Record<TenantUiModuleKey, boolean>>({ ...DEFAULT_TENANT_UI_MODULES });
  /** Tenant `name` from settings (staff sidebar branding); cleared on logout. */
  tenantDisplayName = signal<string | null>(null);
  /** Staff login / brand home landing (#510); default dashboard. */
  staffHomeMode = signal<StaffHomeMode>('dashboard');

  private orderUpdates = new Subject<any>();
  private reservationUpdates = new Subject<any>();
  private ws: WebSocket | null = null;
  /**
   * Sticky latch after WS close 1008 (auth / SECRET_KEY mismatch). Prevents every
   * staff page that calls connectWebSocket() from re-opening and spamming the console (#532).
   * Cleared on logout / disconnectWebSocket().
   */
  private wsAuthFailed = false;

  user$ = this.userSubject.asObservable();
  orderUpdates$ = this.orderUpdates.asObservable();
  reservationUpdates$ = this.reservationUpdates.asObservable();

  constructor() {
    // Skip auth HTTP during prerender/SSR so marketing builds do not hang without an API (#502).
    if (!isPlatformBrowser(this.platformId)) {
      this.authInitialCheckDone$.next(true);
      return;
    }
    this.checkAuth()
      .pipe(finalize(() => this.authInitialCheckDone$.next(true)))
      .subscribe();
  }

  /** One emission after the app bootstrap `checkAuth()` finishes (logged in or not). */
  waitForInitialAuthCheck(): Observable<void> {
    return this.authInitialCheckDone$.pipe(
      filter((done) => done),
      take(1),
      map(() => void 0),
    );
  }

  // Check authentication status with backend (cookies)
  checkAuth(): Observable<User | null> {
    return this.http.get<User | null>(`${this.apiUrl}/users/me`).pipe(
      tap((user) => {
        // Normalize role to lowercase so guards work regardless of API serialization
        const normalized = user?.role
          ? { ...user, role: String(user.role).toLowerCase() as UserRole }
          : user;
        this.userSubject.next(normalized ?? null);
      }),
      catchError(() => {
        this.userSubject.next(null);
        return of(null); // Return null on error
      })
    );
  }

  getCurrentUser(): User | null {
    return this.userSubject.value;
  }

  // Auth
  register(data: any): Observable<RegisterResponse> {
    let params = new HttpParams();
    Object.keys(data).forEach(key => {
      if (data[key] !== null && data[key] !== undefined && data[key] !== '') {
        params = params.set(key, data[key]);
      }
    });
    return this.http.post<RegisterResponse>(`${this.apiUrl}/register`, null, { params });
  }

  recordRegisterPageVisit(body: Record<string, string>): Observable<{ status: string; id?: number }> {
    return this.http.post<{ status: string; id?: number }>(
      `${this.apiUrl}/public/register-visit`,
      body,
    );
  }

  verifyOwnerSignupEmail(email: string, code: string): Observable<{
    status: string;
    email: string;
    tenant_id?: number;
    email_verified: boolean;
  }> {
    return this.http.post<{
      status: string;
      email: string;
      tenant_id?: number;
      email_verified: boolean;
    }>(`${this.apiUrl}/register/verify-email`, { email, code });
  }

  resendOwnerSignupVerification(email: string): Observable<{ status: string; message?: string }> {
    return this.http.post<{ status: string; message?: string }>(
      `${this.apiUrl}/register/resend-verification`,
      { email },
    );
  }

  seedOnboardingStarterProducts(
    products: { name: string; price_cents: number; enabled: boolean }[],
  ): Observable<{ status: string; products: { id: number; name: string; price_cents: number; image_filename: string | null }[] }> {
    return this.http.post<{ status: string; products: { id: number; name: string; price_cents: number; image_filename: string | null }[] }>(
      `${this.apiUrl}/onboarding/starter-products`,
      { products },
    );
  }

  getOnboardingChecklist(): Observable<OnboardingChecklist> {
    return this.http.get<OnboardingChecklist>(`${this.apiUrl}/tenant/onboarding-checklist`);
  }

  dismissOnboardingChecklist(): Observable<{ dismissed: boolean; dismissed_at: string | null }> {
    return this.http.post<{ dismissed: boolean; dismissed_at: string | null }>(
      `${this.apiUrl}/users/me/onboarding-checklist/dismiss`,
      {},
    );
  }

  undismissOnboardingChecklist(): Observable<{ dismissed: boolean; dismissed_at: string | null }> {
    return this.http.post<{ dismissed: boolean; dismissed_at: string | null }>(
      `${this.apiUrl}/users/me/onboarding-checklist/undismiss`,
      {},
    );
  }

  getSaasConfig(): Observable<SaasSubscription> {
    return this.http.get<SaasSubscription>(`${this.apiUrl}/saas/config`);
  }

  getSaasSubscription(): Observable<SaasSubscription> {
    return this.http.get<SaasSubscription>(`${this.apiUrl}/saas/subscription`);
  }

  startSaasTrial(): Observable<SaasSubscription> {
    return this.http.post<SaasSubscription>(`${this.apiUrl}/saas/start-trial`, {});
  }

  createSaasCheckoutSession(successUrl: string, cancelUrl: string): Observable<{ url: string }> {
    return this.http.post<{ url: string }>(`${this.apiUrl}/saas/checkout-session`, {
      success_url: successUrl,
      cancel_url: cancelUrl,
    });
  }

  confirmSaasCheckout(sessionId: string): Observable<SaasSubscription> {
    return this.http.post<SaasSubscription>(`${this.apiUrl}/saas/confirm-checkout`, {
      session_id: sessionId,
    });
  }

  /** Self-hosted login CAPTCHA challenge (#452). */
  getLoginCaptchaChallenge(): Observable<{ id: string; svg: string }> {
    return this.http.get<{ id: string; svg: string }>(`${this.apiUrl}/captcha/challenge`);
  }

  /** Login: sends username/password as application/x-www-form-urlencoded (required by backend OAuth2PasswordRequestForm). May return 403 with require_otp + temp_token when OTP is enabled. After failed attempts may return require_captcha + captcha challenge. */
  login(
    username: string,
    password: string,
    tenantId?: number,
    scope?: 'tenant' | 'provider' | 'courier' | 'platform',
    captcha?: { id: string; answer: string } | null,
  ): Observable<any> {
    let queryParams = new HttpParams();
    if (scope === 'provider') {
      queryParams = queryParams.set('scope', 'provider');
    } else if (scope === 'courier') {
      queryParams = queryParams.set('scope', 'courier');
    } else if (scope === 'platform') {
      queryParams = queryParams.set('scope', 'platform');
    } else if (tenantId != null) {
      queryParams = queryParams.set('tenant_id', tenantId.toString());
    }
    let bodyParams = new HttpParams().set('username', username).set('password', password);
    if (captcha?.id && captcha?.answer) {
      bodyParams = bodyParams.set('captcha_id', captcha.id).set('captcha_answer', captcha.answer);
    }
    const body = bodyParams.toString();
    return this.http.post<any>(`${this.apiUrl}/token`, body, {
      params: queryParams,
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    }).pipe(
      tap(() => {
        this.checkAuth().subscribe();
      })
    );
  }

  /** After login returned 403 with require_otp, submit OTP code to get tokens. */
  loginWithOtp(tempToken: string, code: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/token/otp`, { temp_token: tempToken, code }).pipe(
      tap(() => {
        this.checkAuth().subscribe();
      })
    );
  }

  /** WebAuthn / passkeys (#517). */
  getWebAuthnConfig(): Observable<{ enabled: boolean; rp_name: string }> {
    return this.http.get<{ enabled: boolean; rp_name: string }>(`${this.apiUrl}/webauthn/config`);
  }

  webAuthnSignupOptions(body: {
    tenant_name: string;
    email: string;
    full_name?: string;
    address?: string;
    phone?: string;
    maps_url?: string;
  }): Observable<{ challenge_id: string; publicKey: Record<string, unknown> }> {
    return this.http.post<{ challenge_id: string; publicKey: Record<string, unknown> }>(
      `${this.apiUrl}/webauthn/signup/options`,
      body,
    );
  }

  webAuthnSignupVerify(
    challengeId: string,
    credential: Record<string, unknown>,
  ): Observable<RegisterResponse & { auth_method?: string }> {
    return this.http.post<RegisterResponse & { auth_method?: string }>(
      `${this.apiUrl}/webauthn/signup/verify`,
      { challenge_id: challengeId, credential },
    );
  }

  webAuthnLoginOptions(
    email: string,
    tenantId?: number,
  ): Observable<{ challenge_id: string; publicKey: Record<string, unknown>; has_credentials: boolean }> {
    const body: { email: string; tenant_id?: number } = { email };
    if (tenantId != null) body.tenant_id = tenantId;
    return this.http.post<{
      challenge_id: string;
      publicKey: Record<string, unknown>;
      has_credentials: boolean;
    }>(`${this.apiUrl}/webauthn/login/options`, body);
  }

  webAuthnLoginVerify(
    challengeId: string,
    credential: Record<string, unknown>,
    tenantId?: number,
  ): Observable<any> {
    const body: { challenge_id: string; credential: Record<string, unknown>; tenant_id?: number } = {
      challenge_id: challengeId,
      credential,
    };
    if (tenantId != null) body.tenant_id = tenantId;
    return this.http.post<any>(`${this.apiUrl}/webauthn/login/verify`, body).pipe(
      tap(() => {
        this.checkAuth().subscribe();
      }),
    );
  }

  listWebAuthnCredentials(): Observable<
    {
      id: number;
      friendly_name: string | null;
      device_type: string | null;
      backed_up: boolean;
      created_at: string | null;
      last_used_at: string | null;
      transports: string[] | null;
    }[]
  > {
    return this.http.get<
      {
        id: number;
        friendly_name: string | null;
        device_type: string | null;
        backed_up: boolean;
        created_at: string | null;
        last_used_at: string | null;
        transports: string[] | null;
      }[]
    >(`${this.apiUrl}/webauthn/credentials`);
  }

  webAuthnRegisterOptions(): Observable<{ challenge_id: string; publicKey: Record<string, unknown> }> {
    return this.http.post<{ challenge_id: string; publicKey: Record<string, unknown> }>(
      `${this.apiUrl}/webauthn/register/options`,
      {},
    );
  }

  webAuthnRegisterVerify(
    challengeId: string,
    credential: Record<string, unknown>,
    friendlyName?: string,
  ): Observable<{ status: string; credential: { id: number; friendly_name: string | null } }> {
    return this.http.post<{ status: string; credential: { id: number; friendly_name: string | null } }>(
      `${this.apiUrl}/webauthn/register/verify`,
      { challenge_id: challengeId, credential, friendly_name: friendlyName || null },
    );
  }

  deleteWebAuthnCredential(credentialId: number): Observable<{ status: string }> {
    return this.http.delete<{ status: string }>(`${this.apiUrl}/webauthn/credentials/${credentialId}`);
  }

  requestPasswordReset(
    email: string,
    tenantId?: number,
    scope?: 'provider',
  ): Observable<{ status: string; message: string }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{ status: string; message: string }>(
      `${this.apiUrl}/password-reset/request`,
      {
        email,
        tenant_id: tenantId ?? null,
        scope: scope ?? null,
      },
      { params },
    );
  }

  confirmPasswordReset(token: string, newPassword: string): Observable<{ status: string }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{ status: string }>(
      `${this.apiUrl}/password-reset/confirm`,
      {
        token,
        new_password: newPassword,
      },
      { params },
    );
  }

  getOtpStatus(): Observable<{
    otp_enabled: boolean;
    recovery_codes_remaining: number;
    require_staff_otp?: boolean;
    otp_enrollment_required?: boolean;
    can_disable_otp?: boolean;
  }> {
    return this.http.get<{
      otp_enabled: boolean;
      recovery_codes_remaining: number;
      require_staff_otp?: boolean;
      otp_enrollment_required?: boolean;
      can_disable_otp?: boolean;
    }>(`${this.apiUrl}/users/me/otp/status`);
  }

  setupOtp(): Observable<{ secret: string; provisioning_uri: string }> {
    return this.http.post<{ secret: string; provisioning_uri: string }>(`${this.apiUrl}/users/me/otp/setup`, {});
  }

  confirmOtp(code: string): Observable<{
    status: string;
    otp_enabled: boolean;
    recovery_codes: string[];
  }> {
    return this.http.post<{ status: string; otp_enabled: boolean; recovery_codes: string[] }>(
      `${this.apiUrl}/users/me/otp/confirm`,
      { code },
    );
  }

  /** Replace recovery codes after password re-entry (#400). Plaintext returned once. */
  regenerateOtpRecoveryCodes(password: string): Observable<{
    status: string;
    recovery_codes: string[];
    recovery_codes_remaining: number;
  }> {
    return this.http.post<{
      status: string;
      recovery_codes: string[];
      recovery_codes_remaining: number;
    }>(`${this.apiUrl}/users/me/otp/recovery-codes/regenerate`, { password });
  }

  /** Disable OTP with account password re-entry (logged-in session; #401). */
  disableOtp(password: string): Observable<{ status: string; otp_enabled: boolean }> {
    return this.http.post<{ status: string; otp_enabled: boolean }>(`${this.apiUrl}/users/me/otp/disable`, {
      password,
    });
  }

  /** Reset/replace OTP secret after password (#481). Confirm again to re-enable. */
  resetOtp(password: string): Observable<{
    status: string;
    secret: string;
    provisioning_uri: string;
    otp_enabled: boolean;
  }> {
    return this.http.post<{
      status: string;
      secret: string;
      provisioning_uri: string;
      otp_enabled: boolean;
    }>(`${this.apiUrl}/users/me/otp/reset`, { password });
  }

  registerProvider(data: ProviderRegisterData): Observable<RegisterResponse> {
    return this.http.post<RegisterResponse>(`${this.apiUrl}/register/provider`, data);
  }

  updateProviderMe(data: ProviderUpdateData): Observable<ProviderInfo> {
    return this.http.put<ProviderInfo>(`${this.apiUrl}/provider/me`, data);
  }

  /** Clears local state immediately and returns an Observable that completes when the server has processed logout. Callers should navigate after subscribe. */
  logout(): Observable<unknown> {
    this.userSubject.next(null);
    this.tenantUiModulesResolved.set(false);
    this.tenantUiModules.set({ ...DEFAULT_TENANT_UI_MODULES });
    this.tenantDisplayName.set(null);
    this.staffHomeMode.set('dashboard');
    this.disconnectWebSocket();
    return this.http.post(`${this.apiUrl}/logout`, {}).pipe(
      catchError(() => of(undefined))
    );
  }

  // Refresh token - exchange valid refresh token for new access token
  refreshToken(): Observable<any> {
    return this.http.post(`${this.apiUrl}/refresh`, {}, { withCredentials: true }).pipe(
      tap(() => {
        // Re-check auth to update user state with new token
        this.checkAuth().subscribe();
      })
    );
  }

  // Provider portal (provider-scoped auth)
  getProviderMe(): Observable<ProviderInfo> {
    return this.http.get<ProviderInfo>(`${this.apiUrl}/provider/me`);
  }

  // Courier portal (courier-scoped auth)
  getCourierMe(): Observable<CourierInfo> {
    return this.http.get<CourierInfo>(`${this.apiUrl}/courier/me`);
  }

  /** End-user customer account (#340) — uses customer_access_token cookie. */
  customerRegister(body: {
    email: string;
    password: string;
    full_name?: string;
  }): Observable<{
    status: string;
    id: number;
    email: string;
    email_verified: boolean;
    verification_email_sent: boolean;
  }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{
      status: string;
      id: number;
      email: string;
      email_verified: boolean;
      verification_email_sent: boolean;
    }>(`${this.apiUrl}/customer/register`, body, { params });
  }

  customerLogin(email: string, password: string): Observable<{ status: string; email_verified: boolean; mfa_enabled?: boolean }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{ status: string; email_verified: boolean; mfa_enabled?: boolean }>(
      `${this.apiUrl}/customer/token`,
      { email, password },
      { params, withCredentials: true },
    );
  }

  customerVerifyMfa(tempToken: string, code: string): Observable<{ status: string; email_verified: boolean; mfa_enabled?: boolean }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{ status: string; email_verified: boolean; mfa_enabled?: boolean }>(
      `${this.apiUrl}/customer/mfa/verify`,
      { temp_token: tempToken, code },
      { params, withCredentials: true },
    );
  }

  getCustomerMfaStatus(): Observable<CustomerMfaStatus> {
    return this.http.get<CustomerMfaStatus>(`${this.apiUrl}/customer/mfa/status`, {
      withCredentials: true,
    });
  }

  setupCustomerMfa(): Observable<{ secret: string; provisioning_uri: string }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{ secret: string; provisioning_uri: string }>(
      `${this.apiUrl}/customer/mfa/setup`,
      {},
      { params, withCredentials: true },
    );
  }

  confirmCustomerMfa(code: string): Observable<{
    status: string;
    mfa_enabled: boolean;
    recovery_codes: string[];
  }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{ status: string; mfa_enabled: boolean; recovery_codes: string[] }>(
      `${this.apiUrl}/customer/mfa/confirm`,
      { code },
      { params, withCredentials: true },
    );
  }

  disableCustomerMfa(password: string): Observable<{ status: string; mfa_enabled: boolean }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{ status: string; mfa_enabled: boolean }>(
      `${this.apiUrl}/customer/mfa/disable`,
      { password },
      { params, withCredentials: true },
    );
  }

  regenerateCustomerMfaBackupCodes(password: string): Observable<{
    status: string;
    recovery_codes: string[];
    recovery_codes_remaining: number;
  }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{
      status: string;
      recovery_codes: string[];
      recovery_codes_remaining: number;
    }>(`${this.apiUrl}/customer/mfa/backup-codes`, { password }, { params, withCredentials: true });
  }

  customerLogout(): Observable<unknown> {
    return this.http.post(`${this.apiUrl}/customer/logout`, {}, { withCredentials: true }).pipe(
      catchError(() => of(undefined)),
    );
  }

  getCustomerMe(): Observable<CustomerInfo> {
    return this.http.get<CustomerInfo>(`${this.apiUrl}/customer/me`, { withCredentials: true });
  }

  customerVerifyEmail(token: string): Observable<{ status: string; email: string; email_verified: boolean }> {
    const params = new HttpParams()
      .set('token', token)
      .set('lang', this.language.getLanguage());
    return this.http.get<{ status: string; email: string; email_verified: boolean }>(
      `${this.apiUrl}/customer/verify-email`,
      { params },
    );
  }

  customerResendVerification(email: string): Observable<{ status: string; message: string }> {
    const params = new HttpParams().set('lang', this.language.getLanguage());
    return this.http.post<{ status: string; message: string }>(
      `${this.apiUrl}/customer/resend-verification`,
      { email },
      { params },
    );
  }

  getCustomerOrders(): Observable<{ orders: CustomerOrderSummary[]; count: number }> {
    return this.http.get<{ orders: CustomerOrderSummary[]; count: number }>(
      `${this.apiUrl}/customer/orders`,
      { withCredentials: true },
    );
  }

  /** Issue or return fiscal alta for a customer-owned order (#584). */
  issueCustomerOrderFiscalInvoice(orderId: number): Observable<FiscalInvoicePublic> {
    return this.http.post<FiscalInvoicePublic>(
      `${this.apiUrl}/customer/orders/${orderId}/fiscal-invoice/issue`,
      {},
      { withCredentials: true },
    );
  }

  getCustomerOrderFiscalInvoice(orderId: number): Observable<FiscalInvoicePublic> {
    return this.http.get<FiscalInvoicePublic>(
      `${this.apiUrl}/customer/orders/${orderId}/fiscal-invoice`,
      { withCredentials: true },
    );
  }

  /**
   * Download printable Factura HTML (issues fiscal alta when needed).
   * Uses credentials so the browser cookie is sent; open as blob URL.
   */
  getCustomerOrderInvoiceHtml(orderId: number): Observable<Blob> {
    return this.http.get(`${this.apiUrl}/customer/orders/${orderId}/invoice`, {
      withCredentials: true,
      responseType: 'blob',
    });
  }

  // Platform operator portal
  getPlatformMe(): Observable<PlatformInfo> {
    return this.http.get<PlatformInfo>(`${this.apiUrl}/platform/me`);
  }

  getPlatformMetrics(usageDays: 7 | 30 | 90 | 365 | 1095 = 30): Observable<PlatformMetrics> {
    const params = new HttpParams().set('usage_days', String(usageDays));
    return this.http.get<PlatformMetrics>(`${this.apiUrl}/platform/metrics`, { params });
  }

  getPlatformUsage(days: 7 | 30 | 90 | 365 | 1095 = 30): Observable<PlatformUsageSeries> {
    const params = new HttpParams().set('days', String(days));
    return this.http.get<PlatformUsageSeries>(`${this.apiUrl}/platform/usage`, { params });
  }

  getPlatformTenants(): Observable<PlatformTenantSummary[]> {
    return this.http.get<PlatformTenantSummary[]>(`${this.apiUrl}/platform/tenants`);
  }

  getPlatformSignupAttribution(days: number = 30): Observable<PlatformSignupAttributionResponse> {
    const params = new HttpParams().set('days', String(days));
    return this.http.get<PlatformSignupAttributionResponse>(
      `${this.apiUrl}/platform/signup-attribution`,
      { params },
    );
  }

  getPlatformTenant(tenantId: number): Observable<PlatformTenantDetail> {
    return this.http.get<PlatformTenantDetail>(`${this.apiUrl}/platform/tenants/${tenantId}`);
  }

  getPlatformSupportContacts(): Observable<PlatformSupportContact[]> {
    return this.http.get<PlatformSupportContact[]>(`${this.apiUrl}/platform/support-contacts`);
  }

  replacePlatformSupportContacts(
    contacts: PlatformSupportContact[]
  ): Observable<PlatformSupportContact[]> {
    return this.http.put<PlatformSupportContact[]>(`${this.apiUrl}/platform/support-contacts`, {
      contacts,
    });
  }

  getPlatformActivationSettings(): Observable<PlatformActivationSettings> {
    return this.http.get<PlatformActivationSettings>(
      `${this.apiUrl}/platform/activation-notifications/settings`
    );
  }

  putPlatformActivationSettings(
    body: Partial<PlatformActivationSettings>
  ): Observable<PlatformActivationSettings> {
    return this.http.put<PlatformActivationSettings>(
      `${this.apiUrl}/platform/activation-notifications/settings`,
      body
    );
  }

  getPublicPlatformSupportContacts(): Observable<PlatformSupportContact[]> {
    return this.http.get<PlatformSupportContact[]>(
      `${this.apiUrl}/public/platform-support-contacts`
    );
  }

  getPlatformFeatureDigestSettings(): Observable<PlatformMailSettings> {
    return this.http.get<PlatformMailSettings>(`${this.apiUrl}/platform/feature-digest/settings`);
  }

  updatePlatformFeatureDigestSettings(
    body: Record<string, unknown>
  ): Observable<PlatformMailSettings> {
    return this.http.put<PlatformMailSettings>(
      `${this.apiUrl}/platform/feature-digest/settings`,
      body
    );
  }

  getPlatformFeatureDigestAudience(): Observable<PlatformFeatureDigestAudience> {
    return this.http.get<PlatformFeatureDigestAudience>(
      `${this.apiUrl}/platform/feature-digest/audience`
    );
  }

  getPlatformFeatureDigestCampaigns(): Observable<PlatformFeatureDigestCampaign[]> {
    return this.http.get<PlatformFeatureDigestCampaign[]>(
      `${this.apiUrl}/platform/feature-digest/campaigns`
    );
  }

  createPlatformFeatureDigestCampaign(body: {
    subject: string;
    body_html: string;
    body_text?: string;
    send_now?: boolean;
  }): Observable<PlatformFeatureDigestCampaign> {
    return this.http.post<PlatformFeatureDigestCampaign>(
      `${this.apiUrl}/platform/feature-digest/campaigns`,
      body
    );
  }

  sendPlatformFeatureDigestTest(body: {
    to_email: string;
    subject: string;
    body_html: string;
    body_text?: string;
  }): Observable<{ ok: boolean; to_email: string; detail?: string | null }> {
    return this.http.post<{ ok: boolean; to_email: string; detail?: string | null }>(
      `${this.apiUrl}/platform/feature-digest/test-send`,
      body
    );
  }

  getPlatformSignupCongratsSettings(): Observable<PlatformSignupCongratsSettings> {
    return this.http.get<PlatformSignupCongratsSettings>(
      `${this.apiUrl}/platform/signup-congrats/settings`
    );
  }

  putPlatformSignupCongratsSettings(
    body: Partial<PlatformSignupCongratsSettings>
  ): Observable<PlatformSignupCongratsSettings> {
    return this.http.put<PlatformSignupCongratsSettings>(
      `${this.apiUrl}/platform/signup-congrats/settings`,
      body
    );
  }

  getPlatformSignupCongratsTemplates(): Observable<PlatformSignupCongratsTemplate[]> {
    return this.http.get<PlatformSignupCongratsTemplate[]>(
      `${this.apiUrl}/platform/signup-congrats/templates`
    );
  }

  putPlatformSignupCongratsTemplate(
    locale: string,
    body: { subject: string; body_html: string }
  ): Observable<PlatformSignupCongratsTemplate> {
    return this.http.put<PlatformSignupCongratsTemplate>(
      `${this.apiUrl}/platform/signup-congrats/templates/${encodeURIComponent(locale)}`,
      body
    );
  }

  resetPlatformSignupCongratsTemplate(locale: string): Observable<PlatformSignupCongratsTemplate> {
    return this.http.post<PlatformSignupCongratsTemplate>(
      `${this.apiUrl}/platform/signup-congrats/templates/${encodeURIComponent(locale)}/reset`,
      {}
    );
  }

  getPlatformSignupCongratsLog(): Observable<PlatformSignupCongratsLog[]> {
    return this.http.get<PlatformSignupCongratsLog[]>(`${this.apiUrl}/platform/signup-congrats/log`);
  }

  getCourierOrders(): Observable<CourierOrderSummary[]> {
    return this.http.get<CourierOrderSummary[]>(`${this.apiUrl}/courier/orders`);
  }

  getCourierOrder(orderId: number): Observable<CourierOrderDetail> {
    return this.http.get<CourierOrderDetail>(`${this.apiUrl}/courier/orders/${orderId}`);
  }

  courierOrderAction(orderId: number, action: CourierOrderAction): Observable<CourierOrderDetail> {
    return this.http.post<CourierOrderDetail>(`${this.apiUrl}/courier/orders/${orderId}/actions`, {
      action,
    });
  }

  getProviderCatalog(search?: string): Observable<ProviderCatalogItem[]> {
    let params = new HttpParams();
    if (search) params = params.set('search', search);
    return this.http.get<ProviderCatalogItem[]>(`${this.apiUrl}/provider/catalog`, { params });
  }

  getProviderProducts(): Observable<ProviderProductItem[]> {
    return this.http.get<ProviderProductItem[]>(`${this.apiUrl}/provider/products`);
  }

  createProviderProduct(data: ProviderProductCreate): Observable<ProviderProduct> {
    return this.http.post<ProviderProduct>(`${this.apiUrl}/provider/products`, data);
  }

  updateProviderProduct(id: number, data: Partial<ProviderProductUpdate>): Observable<ProviderProduct> {
    return this.http.put<ProviderProduct>(`${this.apiUrl}/provider/products/${id}`, data);
  }

  deleteProviderProduct(id: number): Observable<{ status: string }> {
    return this.http.delete<{ status: string }>(`${this.apiUrl}/provider/products/${id}`);
  }

  uploadProviderProductImage(productId: number, file: File): Observable<{ id: number; image_filename: string; image_url: string }> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<{ id: number; image_filename: string; image_url: string }>(
      `${this.apiUrl}/provider/products/${productId}/image`,
      formData
    );
  }

  // Products
  getProducts(): Observable<Product[]> {
    return this.http.get<Product[]>(`${this.apiUrl}/products`);
  }

  createProduct(product: Product): Observable<Product> {
    return this.http.post<Product>(`${this.apiUrl}/products`, product);
  }

  updateProduct(id: number, product: Partial<Product>): Observable<Product> {
    return this.http.put<Product>(`${this.apiUrl}/products/${id}`, product);
  }

  deleteProduct(id: number): Observable<void> {
    return this.http.delete<void>(`${this.apiUrl}/products/${id}`);
  }

  deleteAllProducts(): Observable<{ status: string; count: number }> {
    return this.http.delete<{ status: string; count: number }>(`${this.apiUrl}/products/all`);
  }

  uploadProductImage(productId: number, file: File): Observable<Product> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<Product>(`${this.apiUrl}/products/${productId}/image`, formData);
  }

  getProductBulkImportVisionStatus(): Observable<{ configured: boolean }> {
    return this.http.get<{ configured: boolean }>(`${this.apiUrl}/products/bulk-import/vision-status`);
  }

  previewProductBulkImportJson(payload: unknown): Observable<ProductBulkImportPreviewResponse> {
    return this.http.post<ProductBulkImportPreviewResponse>(
      `${this.apiUrl}/products/bulk-import/preview-json`,
      payload
    );
  }

  previewProductBulkImportCsv(
    csv: string,
    useAiMapping = false
  ): Observable<ProductBulkImportPreviewResponse> {
    return this.http.post<ProductBulkImportPreviewResponse>(
      `${this.apiUrl}/products/bulk-import/preview-csv`,
      { csv, use_ai_mapping: useAiMapping }
    );
  }

  previewProductBulkImportVision(file: File): Observable<ProductBulkImportPreviewResponse> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<ProductBulkImportPreviewResponse>(
      `${this.apiUrl}/products/bulk-import/vision/preview`,
      formData
    );
  }

  confirmProductBulkImport(items: ProductBulkImportPreviewRow[]): Observable<ProductBulkImportConfirmResult> {
    return this.http.post<ProductBulkImportConfirmResult>(`${this.apiUrl}/products/bulk-import/confirm`, {
      items,
    });
  }

  previewProductBulkPriceAdjust(
    body: ProductBulkPriceAdjustRequest
  ): Observable<ProductBulkPriceAdjustPreview> {
    return this.http.post<ProductBulkPriceAdjustPreview>(
      `${this.apiUrl}/products/bulk-price-adjust/preview`,
      body
    );
  }

  confirmProductBulkPriceAdjust(
    body: ProductBulkPriceAdjustRequest
  ): Observable<ProductBulkPriceAdjustResult> {
    return this.http.post<ProductBulkPriceAdjustResult>(
      `${this.apiUrl}/products/bulk-price-adjust/confirm`,
      body
    );
  }

  previewTablesBulkImportCsv(csv: string): Observable<MigrationCsvPreviewResponse> {
    return this.http.post<MigrationCsvPreviewResponse>(`${this.apiUrl}/tables/bulk-import/preview-csv`, {
      csv,
    });
  }

  confirmTablesBulkImport(items: MigrationCsvPreviewRow[]): Observable<MigrationCsvConfirmResult> {
    return this.http.post<MigrationCsvConfirmResult>(`${this.apiUrl}/tables/bulk-import/confirm`, { items });
  }

  previewBillingCustomersBulkImportCsv(csv: string): Observable<MigrationCsvPreviewResponse> {
    return this.http.post<MigrationCsvPreviewResponse>(
      `${this.apiUrl}/billing-customers/bulk-import/preview-csv`,
      { csv }
    );
  }

  confirmBillingCustomersBulkImport(items: MigrationCsvPreviewRow[]): Observable<MigrationCsvConfirmResult> {
    return this.http.post<MigrationCsvConfirmResult>(
      `${this.apiUrl}/billing-customers/bulk-import/confirm`,
      { items }
    );
  }

  previewOrdersBulkImportCsv(csv: string): Observable<MigrationCsvPreviewResponse> {
    return this.http.post<MigrationCsvPreviewResponse>(`${this.apiUrl}/orders/bulk-import/preview-csv`, {
      csv,
    });
  }

  confirmOrdersBulkImport(items: MigrationCsvPreviewRow[]): Observable<MigrationCsvConfirmResult> {
    return this.http.post<MigrationCsvConfirmResult>(`${this.apiUrl}/orders/bulk-import/confirm`, { items });
  }

  getProductQuestions(productId: number): Observable<ProductQuestionStaff[]> {
    return this.http.get<ProductQuestionStaff[]>(`${this.apiUrl}/products/${productId}/questions`);
  }

  createProductQuestion(
    productId: number,
    body: ProductQuestionCreatePayload
  ): Observable<ProductQuestionStaff> {
    return this.http.post<ProductQuestionStaff>(`${this.apiUrl}/products/${productId}/questions`, body);
  }

  updateProductQuestion(
    productId: number,
    questionId: number,
    body: ProductQuestionUpdatePayload
  ): Observable<ProductQuestionStaff> {
    return this.http.patch<ProductQuestionStaff>(
      `${this.apiUrl}/products/${productId}/questions/${questionId}`,
      body
    );
  }

  deleteProductQuestion(productId: number, questionId: number): Observable<{ status: string; id: number }> {
    return this.http.delete<{ status: string; id: number }>(
      `${this.apiUrl}/products/${productId}/questions/${questionId}`
    );
  }

  reorderProductQuestions(productId: number, questionIds: number[]): Observable<ProductQuestionStaff[]> {
    return this.http.put<ProductQuestionStaff[]>(`${this.apiUrl}/products/${productId}/questions/reorder`, {
      question_ids: questionIds,
    });
  }

  getProductImageUrl(product: Product): string | null {
    if (!product.image_filename) return null;
    // Provider images have full path like "providers/{token}/products/{filename}"
    if (product.image_filename.startsWith('providers/')) {
      return `${this.apiUrl}/uploads/${product.image_filename}`;
    }
    // Regular product images are in tenant folder
    if (!product.tenant_id) return null;
    return `${this.apiUrl}/uploads/${product.tenant_id}/products/${product.image_filename}`;
  }

  // Floors
  getFloors(): Observable<Floor[]> {
    return this.http.get<Floor[]>(`${this.apiUrl}/floors`);
  }

  createFloor(name: string, sortOrder?: number): Observable<Floor> {
    const body: { name: string; sort_order?: number } = { name };
    if (sortOrder !== undefined) body.sort_order = sortOrder;
    return this.http.post<Floor>(`${this.apiUrl}/floors`, body);
  }

  updateFloor(id: number, data: Partial<Floor>): Observable<Floor> {
    return this.http.put<Floor>(`${this.apiUrl}/floors/${id}`, data);
  }

  deleteFloor(id: number): Observable<void> {
    return this.http.delete<void>(`${this.apiUrl}/floors/${id}`);
  }

  // Tables
  getTables(): Observable<Table[]> {
    return this.http.get<Table[]>(`${this.apiUrl}/tables`);
  }

  getTablesWithStatus(): Observable<CanvasTable[]> {
    return this.http.get<CanvasTable[]>(`${this.apiUrl}/tables/with-status`);
  }

  // Reservations (staff)
  getHostCalendar(params: { from_date: string; to_date: string }): Observable<HostCalendarResponse> {
    const httpParams = new HttpParams()
      .set('from_date', params.from_date)
      .set('to_date', params.to_date);
    return this.http.get<HostCalendarResponse>(`${this.apiUrl}/reservations/host-calendar`, {
      params: httpParams,
    });
  }

  getReservations(params?: {
    date?: string;
    from_date?: string;
    to_date?: string;
    status?: string;
    phone?: string;
  }): Observable<Reservation[]> {
    let httpParams = new HttpParams();
    if (params?.date) httpParams = httpParams.set('reservation_date', params.date);
    if (params?.from_date) httpParams = httpParams.set('from_date', params.from_date);
    if (params?.to_date) httpParams = httpParams.set('to_date', params.to_date);
    if (params?.status) httpParams = httpParams.set('status', params.status);
    if (params?.phone) httpParams = httpParams.set('phone', params.phone);
    return this.http.get<Reservation[]>(`${this.apiUrl}/reservations`, { params: httpParams });
  }

  getWaitingList(params?: {
    status?: string;
    phone?: string;
    active_only?: boolean;
    for_date?: string;
  }): Observable<WaitingListEntry[]> {
    let httpParams = new HttpParams();
    if (params?.status) httpParams = httpParams.set('status', params.status);
    if (params?.phone) httpParams = httpParams.set('phone', params.phone);
    if (params?.active_only === false) httpParams = httpParams.set('active_only', 'false');
    if (params?.for_date) httpParams = httpParams.set('for_date', params.for_date);
    return this.http.get<WaitingListEntry[]>(`${this.apiUrl}/waiting-list`, { params: httpParams });
  }

  createWaitingListEntry(data: WaitingListEntryCreate): Observable<WaitingListEntry> {
    return this.http.post<WaitingListEntry>(`${this.apiUrl}/waiting-list`, data);
  }

  updateWaitingListStatus(
    id: number,
    status: WaitingListStatus,
    opts?: { table_id?: number },
  ): Observable<WaitingListEntry> {
    const body: { status: WaitingListStatus; table_id?: number } = { status };
    if (opts?.table_id != null) body.table_id = opts.table_id;
    return this.http.put<WaitingListEntry>(`${this.apiUrl}/waiting-list/${id}/status`, body);
  }

  /** Notify waiting guest (WhatsApp/email when opted in) and mark notified (#551). */
  notifyWaitingListEntry(id: number): Observable<WaitingListNotifyResult> {
    return this.http.post<WaitingListNotifyResult>(`${this.apiUrl}/waiting-list/${id}/notify`, {});
  }

  /** Soft-delete waiting-list entry (staff Remove; kept for audit) (#558). */
  softDeleteWaitingListEntry(id: number): Observable<WaitingListEntry> {
    return this.http.delete<WaitingListEntry>(`${this.apiUrl}/waiting-list/${id}`);
  }

  /** Get most recent reservation by phone for pre-filling new reservation form. Returns null if none found. */
  getReservationPrefillByPhone(phone: string): Observable<Reservation | null> {
    const trimmed = phone?.trim();
    if (!trimmed) return of(null);
    return this.http.get<Reservation>(`${this.apiUrl}/reservations/prefill-by-phone`, {
      params: { phone: trimmed },
    }).pipe(
      catchError(() => of(null)),
    );
  }

  getReservation(id: number): Observable<Reservation> {
    return this.http.get<Reservation>(`${this.apiUrl}/reservations/${id}`);
  }

  getOverbookingReport(date: string, timeFrom?: string, timeTo?: string): Observable<OverbookingReport> {
    let params = new HttpParams().set('date_str', date);
    if (timeFrom) params = params.set('time_from', timeFrom);
    if (timeTo) params = params.set('time_to', timeTo);
    return this.http.get<OverbookingReport>(`${this.apiUrl}/reservations/overbooking-report`, { params });
  }

  getUpcomingNoTableCount(date: string, reservationId?: number): Observable<{ count: number }> {
    let params = new HttpParams().set('date_str', date);
    if (reservationId != null) params = params.set('reservation_id', reservationId.toString());
    return this.http.get<{ count: number }>(`${this.apiUrl}/reservations/upcoming-no-table-count`, { params });
  }

  getSlotCapacity(
    date: string,
    time: string,
    excludeReservationId?: number,
    floorId?: number | null
  ): Observable<{
    total_seats: number;
    total_tables: number;
    reserved_guests: number;
    reserved_parties: number;
    seats_left: number;
    tables_left: number;
  }> {
    let params = new HttpParams().set('date_str', date).set('time_str', time);
    if (excludeReservationId != null) params = params.set('exclude_reservation_id', excludeReservationId.toString());
    if (floorId != null && floorId > 0) params = params.set('floor_id', String(floorId));
    return this.http.get<{
      total_seats: number;
      total_tables: number;
      reserved_guests: number;
      reserved_parties: number;
      seats_left: number;
      tables_left: number;
    }>(`${this.apiUrl}/reservations/slot-capacity`, { params });
  }

  createReservation(data: ReservationCreate, idempotencyKey?: string): Observable<Reservation> {
    const headers = idempotencyKey
      ? new HttpHeaders({ 'Idempotency-Key': idempotencyKey })
      : undefined;
    return this.http.post<Reservation>(`${this.apiUrl}/reservations`, data, { headers });
  }

  updateReservation(id: number, data: ReservationUpdate): Observable<Reservation> {
    return this.http.put<Reservation>(`${this.apiUrl}/reservations/${id}`, data);
  }

  updateReservationStatus(id: number, status: ReservationStatus): Observable<Reservation> {
    return this.http.put<Reservation>(`${this.apiUrl}/reservations/${id}/status`, { status });
  }

  seatReservation(id: number, tableId: number): Observable<Reservation> {
    return this.http.put<Reservation>(`${this.apiUrl}/reservations/${id}/seat`, { table_id: tableId });
  }

  finishReservation(id: number): Observable<Reservation> {
    return this.http.put<Reservation>(`${this.apiUrl}/reservations/${id}/finish`, {});
  }

  /** Response indicates which channel(s) were used. */
  sendReservationReminder(id: number): Observable<{
    email_sent: boolean;
    whatsapp_sent: boolean;
    to_email?: string | null;
    to_phone?: string | null;
  }> {
    return this.http.post<{
      email_sent: boolean;
      whatsapp_sent: boolean;
      to_email?: string | null;
      to_phone?: string | null;
    }>(`${this.apiUrl}/reservations/${id}/send-reminder`, {});
  }

  // Reservations (public - no auth)
  getReservationByToken(token: string): Observable<Reservation> {
    return this.http.get<Reservation>(`${this.apiUrl}/reservations/by-token`, { params: { token } });
  }

  createReservationPublic(data: ReservationCreate, idempotencyKey?: string): Observable<Reservation> {
    const headers = idempotencyKey
      ? new HttpHeaders({ 'Idempotency-Key': idempotencyKey })
      : undefined;
    return this.http.post<Reservation>(`${this.apiUrl}/reservations`, data, { headers });
  }

  /** Client key for Idempotency-Key on reservation create (UUID, 8–64 chars). */
  newReservationIdempotencyKey(): string {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      return crypto.randomUUID();
    }
    return `res${Date.now()}${Math.random().toString(36).slice(2, 12)}`;
  }

  getNextAvailableReservation(
    tenantId: number,
    date: string,
    partySize?: number,
    /** 0 = staff (earliest slot same day); omit/default 10 = public book lead time */
    minLeadMinutes?: number,
    /** lunch|dinner when opening hours have a break */
    service?: 'lunch' | 'dinner' | null,
    floorId?: number | null
  ): Observable<{ date: string; time: string }> {
    let params: Record<string, string> = { tenant_id: tenantId.toString(), date };
    if (partySize != null && partySize > 0) params['party_size'] = String(partySize);
    if (minLeadMinutes !== undefined) params['min_lead_minutes'] = String(minLeadMinutes);
    if (service === 'lunch' || service === 'dinner') params['service'] = service;
    if (floorId != null && floorId > 0) params['floor_id'] = String(floorId);
    return this.http.get<{ date: string; time: string }>(`${this.apiUrl}/reservations/next-available`, { params });
  }

  getReservationBookCalendar(
    tenantId: number,
    year: number,
    month: number
  ): Observable<ReservationBookCalendarResponse> {
    return this.http.get<ReservationBookCalendarResponse>(`${this.apiUrl}/reservations/book-calendar`, {
      params: {
        tenant_id: String(tenantId),
        year: String(year),
        month: String(month),
      },
    });
  }

  getReservationBookWeekSlots(
    tenantId: number,
    partySize: number,
    weekAnchor?: string | null,
    excludeReservationId?: number | null,
    service?: 'lunch' | 'dinner' | null,
    floorId?: number | null
  ): Observable<ReservationBookWeekSlotsResponse> {
    const params: Record<string, string> = {
      tenant_id: String(tenantId),
      party_size: String(partySize),
    };
    if (weekAnchor?.trim()) params['week_anchor'] = weekAnchor.trim();
    if (excludeReservationId != null && excludeReservationId > 0) {
      params['exclude_reservation_id'] = String(excludeReservationId);
    }
    if (service === 'lunch' || service === 'dinner') params['service'] = service;
    if (floorId != null && floorId > 0) params['floor_id'] = String(floorId);
    return this.http.get<ReservationBookWeekSlotsResponse>(`${this.apiUrl}/reservations/book-week-slots`, {
      params,
    });
  }

  getReservationBookMonthDayStates(
    tenantId: number,
    year: number,
    month: number,
    partySize: number,
    excludeReservationId?: number | null,
    service?: 'lunch' | 'dinner' | null,
    floorId?: number | null
  ): Observable<ReservationBookMonthDayStatesResponse> {
    const params: Record<string, string> = {
      tenant_id: String(tenantId),
      year: String(year),
      month: String(month),
      party_size: String(partySize),
    };
    if (excludeReservationId != null && excludeReservationId > 0) {
      params['exclude_reservation_id'] = String(excludeReservationId);
    }
    if (service === 'lunch' || service === 'dinner') params['service'] = service;
    if (floorId != null && floorId > 0) params['floor_id'] = String(floorId);
    return this.http.get<ReservationBookMonthDayStatesResponse>(
      `${this.apiUrl}/reservations/book-month-day-states`,
      { params }
    );
  }

  getReservationBookDaySlots(
    tenantId: number,
    date: string,
    partySize: number,
    excludeReservationId?: number | null,
    service?: 'lunch' | 'dinner' | null,
    floorId?: number | null
  ): Observable<ReservationBookDaySlotsResponse> {
    const params: Record<string, string> = {
      tenant_id: String(tenantId),
      date: date.trim(),
      party_size: String(partySize),
    };
    if (excludeReservationId != null && excludeReservationId > 0) {
      params['exclude_reservation_id'] = String(excludeReservationId);
    }
    if (service === 'lunch' || service === 'dinner') params['service'] = service;
    if (floorId != null && floorId > 0) params['floor_id'] = String(floorId);
    return this.http.get<ReservationBookDaySlotsResponse>(`${this.apiUrl}/reservations/book-day-slots`, {
      params,
    });
  }

  cancelReservationPublic(id: number, token: string): Observable<Reservation> {
    return this.http.put<Reservation>(`${this.apiUrl}/reservations/${id}/cancel`, {}, { params: { token } });
  }

  /** Public: update reservation by token (delay notice, reservation notes, customer notes). */
  updateReservationPublic(id: number, token: string, body: PublicReservationUpdate): Observable<Reservation> {
    return this.http.put<Reservation>(`${this.apiUrl}/reservations/${id}/public`, body ?? {}, { params: { token } });
  }

  createTable(name: string, floorId?: number): Observable<Table> {
    const body: { name: string; floor_id?: number } = { name };
    if (floorId !== undefined) body.floor_id = floorId;
    return this.http.post<Table>(`${this.apiUrl}/tables`, body);
  }

  updateTable(id: number, data: Partial<Table>): Observable<Table> {
    return this.http.put<Table>(`${this.apiUrl}/tables/${id}`, data);
  }

  createTableGroup(
    tableIds: number[],
    options?: { allowMultipleOccupied?: boolean },
  ): Observable<{ id: number; table_ids: number[]; tenant_id: number }> {
    return this.http.post<{ id: number; table_ids: number[]; tenant_id: number }>(
      `${this.apiUrl}/table-groups`,
      {
        table_ids: tableIds,
        allow_multiple_occupied: !!options?.allowMultipleOccupied,
      },
    );
  }

  /** Merge unpaid open orders for a table (and joined members) into one order for payment. */
  combineTableOpenOrders(tableId: number): Observable<{
    order_id: number;
    merged_from_order_ids: number[];
    table_ids: number[];
    customer_name?: string | null;
  }> {
    return this.http.post<{
      order_id: number;
      merged_from_order_ids: number[];
      table_ids: number[];
      customer_name?: string | null;
    }>(`${this.apiUrl}/tables/${tableId}/combine-open-orders`, {});
  }

  deleteTableGroup(groupId: number): Observable<{ dissolved: boolean; id: number; table_ids: number[] }> {
    return this.http.delete<{ dissolved: boolean; id: number; table_ids: number[] }>(
      `${this.apiUrl}/table-groups/${groupId}`
    );
  }

  deleteTable(id: number, reassignToTableId?: number): Observable<{ status: string; id: number }> {
    let url = `${this.apiUrl}/tables/${id}`;
    if (reassignToTableId != null) {
      url += `?reassign_to_table_id=${reassignToTableId}`;
    }
    return this.http.delete<{ status: string; id: number }>(url);
  }

  // Table Session Management
  activateTable(tableId: number): Observable<TableActivateResponse> {
    return this.http.post<TableActivateResponse>(`${this.apiUrl}/tables/${tableId}/activate`, {});
  }

  closeTable(
    tableId: number,
    opts?: { override_password?: string },
  ): Observable<TableCloseResponse> {
    const body =
      opts?.override_password != null && opts.override_password !== ''
        ? { override_password: opts.override_password }
        : {};
    return this.http.post<TableCloseResponse>(`${this.apiUrl}/tables/${tableId}/close`, body);
  }

  regenerateTablePin(tableId: number): Observable<TableActivateResponse> {
    return this.http.post<TableActivateResponse>(`${this.apiUrl}/tables/${tableId}/regenerate-pin`, {});
  }

  assignWaiterToTable(tableId: number, waiterId: number | null): Observable<any> {
    return this.http.put(`${this.apiUrl}/tables/${tableId}/assign-waiter`, { waiter_id: waiterId });
  }

  assignWaiterToFloor(floorId: number, waiterId: number | null): Observable<any> {
    return this.http.put(`${this.apiUrl}/floors/${floorId}/assign-waiter`, { waiter_id: waiterId });
  }

  getWaiters(): Observable<User[]> {
    return this.http.get<User[]>(`${this.apiUrl}/users`).pipe(
      map((users: User[]) => users.filter(u => u.role === 'waiter'))
    );
  }

  /** Tenant users with courier role (for Satisfecho Delivery assign). Uses ORDER_READ-scoped endpoint. */
  getCouriers(): Observable<User[]> {
    return this.http.get<User[]>(`${this.apiUrl}/users/couriers`).pipe(
      catchError(() => of([]))
    );
  }

  // Orders
  getOrders(includeRemoved: boolean = false): Observable<Order[]> {
    const params = includeRemoved ? { params: { include_removed: 'true' } } : {};
    return this.http.get<Order[]>(`${this.apiUrl}/orders`, params);
  }

  createSatisfechoDeliveryOrder(body: SatisfechoDeliveryOrderCreate): Observable<SatisfechoDeliveryOrderResponse> {
    return this.http.post<SatisfechoDeliveryOrderResponse>(`${this.apiUrl}/orders/satisfecho-delivery`, body);
  }

  /** Public guest: create Satisfecho Delivery order (address + phone required). */
  createPublicSatisfechoDeliveryOrder(
    tenantId: number,
    body: PublicSatisfechoDeliveryOrderCreate,
  ): Observable<PublicSatisfechoDeliveryOrderResponse> {
    // withCredentials so a verified customer_access_token cookie can link order.customer_id (#585).
    return this.http.post<PublicSatisfechoDeliveryOrderResponse>(
      `${this.apiUrl}/public/tenants/${tenantId}/satisfecho-delivery`,
      body,
      { withCredentials: true },
    );
  }

  getPublicSatisfechoDeliveryConfig(tenantId: number): Observable<PublicSatisfechoDeliveryConfig> {
    return this.http.get<PublicSatisfechoDeliveryConfig>(
      `${this.apiUrl}/public/tenants/${tenantId}/satisfecho-delivery-config`,
    );
  }

  getPublicDeliveryOrderStatus(
    orderId: number,
    publicOrderToken: string,
  ): Observable<PublicDeliveryTrackStatus> {
    const params = new HttpParams().set('public_order_token', publicOrderToken);
    return this.http.get<PublicDeliveryTrackStatus>(
      `${this.apiUrl}/public/orders/${orderId}/delivery-status`,
      { params },
    );
  }

  updateOrderDelivery(orderId: number, body: OrderDeliveryUpdate): Observable<SatisfechoDeliveryOrderResponse> {
    return this.http.put<SatisfechoDeliveryOrderResponse>(`${this.apiUrl}/orders/${orderId}/delivery`, body);
  }

  /** Staff-only: get a short-lived token to open the public menu for a table without PIN. */
  getStaffMenuToken(tableId: number): Observable<{
    token: string;
    table_token: string;
    expires_in: number;
    staff_display_name?: string | null;
    staff_user_id?: number | null;
  }> {
    return this.http.get<{
      token: string;
      table_token: string;
      expires_in: number;
      staff_display_name?: string | null;
      staff_user_id?: number | null;
    }>(`${this.apiUrl}/tables/${tableId}/staff-menu-token`);
  }

  updateOrderStatus(orderId: number, status: string): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/status`, { status });
  }

  updateOrderItemStatus(orderId: number, itemId: number, status: string, userId?: number): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/${itemId}/status`, {
      status,
      user_id: userId
    });
  }

  /** Batch item status update (#586). */
  updateOrderItemsBatchStatus(
    orderId: number,
    items: { item_id: number; status: string }[],
    userId?: number,
  ): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/batch-status`, {
      items,
      user_id: userId,
    });
  }

  /** Mark specific lines delivered in one request (#586). */
  markOrderItemsDelivered(orderId: number, itemIds: number[], userId?: number): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/mark-delivered`, {
      item_ids: itemIds,
      user_id: userId,
    });
  }

  /** Replace product on an unpaid undelivered line (#586). */
  replaceOrderItemStaff(
    orderId: number,
    itemId: number,
    body: {
      product_id: number;
      source?: 'tenant_product' | 'product' | null;
      notes?: string | null;
      customization_answers?: Record<string, unknown> | null;
      line_modifiers?: OrderLineModifiers | Record<string, unknown> | null;
    },
  ): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/${itemId}/replace`, body);
  }

  holdOrderItem(orderId: number, itemId: number): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/${itemId}/hold`, {});
  }

  fireOrderItem(orderId: number, itemId: number): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/${itemId}/fire`, {});
  }

  private guestOrderMutationParams(
    sessionId?: string,
    extras?: { pin?: string; staffAccess?: string; reason?: string },
  ): HttpParams {
    let params = new HttpParams();
    if (sessionId) {
      params = params.set('session_id', sessionId);
    }
    if (extras?.pin) {
      params = params.set('pin', extras.pin);
    }
    if (extras?.staffAccess) {
      params = params.set('staff_access', extras.staffAccess);
    }
    if (extras?.reason) {
      params = params.set('reason', extras.reason);
    }
    return params;
  }

  removeOrderItem(
    tableToken: string,
    orderId: number,
    itemId: number,
    sessionId?: string,
    reason?: string,
    pin?: string,
    staffAccess?: string,
  ): Observable<any> {
    const url = `${this.apiUrl}/menu/${tableToken}/order/${orderId}/items/${itemId}`;
    return this.http.delete(url, {
      params: this.guestOrderMutationParams(sessionId, { pin, staffAccess, reason }),
    });
  }

  updateOrderItemQuantity(
    tableToken: string,
    orderId: number,
    itemId: number,
    quantity: number,
    sessionId?: string,
    pin?: string,
    staffAccess?: string,
  ): Observable<any> {
    const url = `${this.apiUrl}/menu/${tableToken}/order/${orderId}/items/${itemId}`;
    return this.http.put(
      url,
      { quantity },
      { params: this.guestOrderMutationParams(sessionId, { pin, staffAccess }) },
    );
  }

  cancelOrder(
    tableToken: string,
    orderId: number,
    sessionId?: string,
    pin?: string,
    staffAccess?: string,
  ): Observable<any> {
    const url = `${this.apiUrl}/menu/${tableToken}/order/${orderId}`;
    return this.http.delete(url, {
      params: this.guestOrderMutationParams(sessionId, { pin, staffAccess }),
    });
  }

  // Restaurant staff endpoints
  markOrderPaid(
    orderId: number,
    paymentMethod: string,
    opts?: {
      tipPercent?: number | null;
      tipAmountCents?: number | null;
      amountPaidCents?: number | null;
      tipEntryMode?: 'preset' | 'overpayment';
    }
  ): Observable<any> {
    const body: {
      payment_method: string;
      tip_percent?: number;
      tip_amount_cents?: number;
      amount_paid_cents?: number;
    } = { payment_method: paymentMethod };
    const mode = opts?.tipEntryMode ?? 'preset';
    if (mode === 'overpayment') {
      const t = opts?.tipAmountCents != null ? Math.max(0, Math.floor(opts.tipAmountCents)) : 0;
      body.tip_amount_cents = t;
      if (opts?.amountPaidCents != null && opts.amountPaidCents >= 0) {
        body.amount_paid_cents = Math.floor(opts.amountPaidCents);
      }
    } else if (opts?.tipPercent != null && opts.tipPercent > 0) {
      body.tip_percent = opts.tipPercent;
    }
    return this.http.put(`${this.apiUrl}/orders/${orderId}/mark-paid`, body);
  }

  getOrderPayments(orderId: number): Observable<{
    order_id: number;
    amount_due_cents: number;
    amount_paid_cents: number;
    amount_remaining_cents: number;
    payments: OrderPaymentLeg[];
    paid_at?: string | null;
  }> {
    return this.http.get<{
      order_id: number;
      amount_due_cents: number;
      amount_paid_cents: number;
      amount_remaining_cents: number;
      payments: OrderPaymentLeg[];
      paid_at?: string | null;
    }>(`${this.apiUrl}/orders/${orderId}/payments`);
  }

  recordOrderPayment(
    orderId: number,
    body: {
      amount_cents?: number | null;
      payment_method: string;
      payer_label?: string | null;
      tip_amount_cents?: number | null;
      note?: string | null;
      order_item_ids?: number[] | null;
      guest_session_id?: string | null;
    }
  ): Observable<{
    status: string;
    order_id: number;
    payment: OrderPaymentLeg;
    amount_due_cents: number;
    amount_paid_cents: number;
    amount_remaining_cents: number;
    payments: OrderPaymentLeg[];
    paid_at?: string | null;
    payment_method?: string | null;
    unallocated_order_item_ids?: number[];
    guest_sessions?: OrderGuestSessionGroup[];
  }> {
    return this.http.post<{
      status: string;
      order_id: number;
      payment: OrderPaymentLeg;
      amount_due_cents: number;
      amount_paid_cents: number;
      amount_remaining_cents: number;
      payments: OrderPaymentLeg[];
      paid_at?: string | null;
      payment_method?: string | null;
      unallocated_order_item_ids?: number[];
    }>(`${this.apiUrl}/orders/${orderId}/payments`, body);
  }

  voidOrderPayment(orderId: number, paymentId: number): Observable<{
    status: string;
    order_id: number;
    amount_remaining_cents: number;
    payments: OrderPaymentLeg[];
  }> {
    return this.http.delete<{
      status: string;
      order_id: number;
      amount_remaining_cents: number;
      payments: OrderPaymentLeg[];
    }>(`${this.apiUrl}/orders/${orderId}/payments/${paymentId}`);
  }

  /** Sync a sale queued while offline (cash paid or deferred card). See docs/0063-offline-capable-client.md. */
  syncOfflineCashOrder(body: {
    idempotency_key: string;
    table_id: number;
    items: { product_id: number; quantity: number; notes?: string }[];
    customer_name?: string;
    notes?: string;
    client_created_at?: string;
    payment_intent?: 'cash' | 'card';
    /** Cash-only tip cents (#591); omit for card. */
    tip_amount_cents?: number;
  }): Observable<{
    status: string;
    order_id: number;
    payment_method: string | null;
    payment_intent: string;
    needs_payment: boolean;
    paid_at: string | null;
    table_id: number | null;
    table_name: string | null;
    idempotency_key: string;
    tip_amount_cents?: number | null;
  }> {
    return this.http.post<{
      status: string;
      order_id: number;
      payment_method: string | null;
      payment_intent: string;
      needs_payment: boolean;
      paid_at: string | null;
      table_id: number | null;
      table_name: string | null;
      idempotency_key: string;
      tip_amount_cents?: number | null;
    }>(`${this.apiUrl}/orders/offline-cash`, body);
  }

  /** Sync add-item queued while offline onto an open table order (#590). 409 = conflict UI. */
  syncOfflineAddItems(body: {
    idempotency_key: string;
    order_id: number;
    table_id: number;
    items: { product_id: number; quantity: number; notes?: string }[];
    expected_fingerprint: string;
    force?: boolean;
    client_created_at?: string;
  }): Observable<{
    status: string;
    order_id: number;
    table_id: number | null;
    table_name: string | null;
    fingerprint: string | null;
    idempotency_key: string;
  }> {
    return this.http.post<{
      status: string;
      order_id: number;
      table_id: number | null;
      table_name: string | null;
      fingerprint: string | null;
      idempotency_key: string;
    }>(`${this.apiUrl}/orders/offline-add-items`, body);
  }

  /** Deliver all active items and mark order paid in one request (staff fast checkout). */
  finishOrder(
    orderId: number,
    paymentMethod: string,
    opts?: {
      tipPercent?: number | null;
      tipAmountCents?: number | null;
      amountPaidCents?: number | null;
      tipEntryMode?: 'preset' | 'overpayment';
    }
  ): Observable<any> {
    const body: {
      payment_method: string;
      tip_percent?: number;
      tip_amount_cents?: number;
      amount_paid_cents?: number;
    } = { payment_method: paymentMethod };
    const mode = opts?.tipEntryMode ?? 'preset';
    if (mode === 'overpayment') {
      const t = opts?.tipAmountCents != null ? Math.max(0, Math.floor(opts.tipAmountCents)) : 0;
      body.tip_amount_cents = t;
      if (opts?.amountPaidCents != null && opts.amountPaidCents >= 0) {
        body.amount_paid_cents = Math.floor(opts.amountPaidCents);
      }
    } else if (opts?.tipPercent != null && opts.tipPercent > 0) {
      body.tip_percent = opts.tipPercent;
    }
    return this.http.put(`${this.apiUrl}/orders/${orderId}/finish`, body);
  }

  unmarkOrderPaid(orderId: number): Observable<{ status: string; order_id: number; new_status: string }> {
    return this.http.put<{ status: string; order_id: number; new_status: string }>(
      `${this.apiUrl}/orders/${orderId}/unmark-paid`,
      {}
    );
  }

  /** Staff-readable cash-control flags for Orders UI (#471 / #472 / #465). */
  getOrderPaymentPolicy(): Observable<{
    unmark_paid_managers_only: boolean;
    unmark_paid_roles: string[];
    unmark_paid_candidate_roles: string[];
    can_unmark_paid: boolean;
    delete_paid_orders_owner_only: boolean;
    can_delete_unpaid_orders: boolean;
    can_delete_paid_orders: boolean;
    strict_must_pay_to_close?: boolean;
    strict_must_pay_dine_in?: boolean;
    strict_must_pay_takeaway?: boolean;
    strict_must_pay_delivery?: boolean;
    strict_must_pay_allow_override?: boolean;
    can_strict_must_pay_override?: boolean;
  }> {
    return this.http.get<{
      unmark_paid_managers_only: boolean;
      unmark_paid_roles: string[];
      unmark_paid_candidate_roles: string[];
      can_unmark_paid: boolean;
      delete_paid_orders_owner_only: boolean;
      can_delete_unpaid_orders: boolean;
      can_delete_paid_orders: boolean;
      strict_must_pay_to_close?: boolean;
      strict_must_pay_dine_in?: boolean;
      strict_must_pay_takeaway?: boolean;
      strict_must_pay_delivery?: boolean;
      strict_must_pay_allow_override?: boolean;
      can_strict_must_pay_override?: boolean;
    }>(`${this.apiUrl}/tenant/order-payment-policy`);
  }

  deleteOrder(
    orderId: number,
    opts?: { override_password?: string },
  ): Observable<{ status: string; order_id: number }> {
    const body =
      opts?.override_password != null && opts.override_password !== ''
        ? { override_password: opts.override_password }
        : undefined;
    return this.http.delete<{ status: string; order_id: number }>(
      `${this.apiUrl}/orders/${orderId}`,
      body ? { body } : {},
    );
  }

  /** Owner/admin: audit trail for one order (#473). */
  getOrderChangeEvents(orderId: number): Observable<{
    order_id: number;
    deleted_at: string | null;
    events: OrderChangeEvent[];
    count: number;
  }> {
    return this.http.get<{
      order_id: number;
      deleted_at: string | null;
      events: OrderChangeEvent[];
      count: number;
    }>(`${this.apiUrl}/orders/${orderId}/change-events`);
  }

  /** Owner/admin: tenant audit list with optional date / order filter (#473). */
  listOrderChangeEvents(opts?: {
    fromDate?: string;
    toDate?: string;
    orderId?: number;
    limit?: number;
  }): Observable<{ events: OrderChangeEvent[]; count: number }> {
    let params = new HttpParams();
    if (opts?.fromDate) params = params.set('from_date', opts.fromDate);
    if (opts?.toDate) params = params.set('to_date', opts.toDate);
    if (opts?.orderId != null) params = params.set('order_id', String(opts.orderId));
    if (opts?.limit != null) params = params.set('limit', String(opts.limit));
    return this.http.get<{ events: OrderChangeEvent[]; count: number }>(
      `${this.apiUrl}/orders/change-events`,
      { params },
    );
  }

  listTenantActivityEvents(opts?: {
    fromDate?: string;
    toDate?: string;
    category?: string;
    action?: string;
    limit?: number;
  }): Observable<{ events: TenantActivityEvent[]; count: number }> {
    let params = new HttpParams();
    if (opts?.fromDate) params = params.set('from_date', opts.fromDate);
    if (opts?.toDate) params = params.set('to_date', opts.toDate);
    if (opts?.category) params = params.set('category', opts.category);
    if (opts?.action) params = params.set('action', opts.action);
    if (opts?.limit != null) params = params.set('limit', String(opts.limit));
    return this.http.get<{ events: TenantActivityEvent[]; count: number }>(
      `${this.apiUrl}/tenant/activity-events`,
      { params },
    );
  }

  reportClientError(body: {
    message: string;
    source?: string;
    path?: string;
    request_id?: string | null;
    stack?: string;
  }): Observable<{ ok: boolean; request_id?: string | null }> {
    return this.http.post<{ ok: boolean; request_id?: string | null }>(
      `${this.apiUrl}/client-errors`,
      body,
    );
  }

  setOrderBillingCustomer(orderId: number, billingCustomerId: number | null): Observable<{ order_id: number; billing_customer_id: number | null }> {
    return this.http.put<{ order_id: number; billing_customer_id: number | null }>(
      `${this.apiUrl}/orders/${orderId}/billing-customer`,
      { billing_customer_id: billingCustomerId }
    );
  }

  /** Staff email invoice / Factura HTML to guest mailbox (#549). */
  sendOrderInvoiceEmail(
    orderId: number,
    body: { to_email: string; billing_customer_id?: number | null },
  ): Observable<{
    ok: boolean;
    order_id: number;
    to_email: string;
    already_sent: boolean;
    previous_sent_at?: string | null;
    sent_at: string;
  }> {
    return this.http.post<{
      ok: boolean;
      order_id: number;
      to_email: string;
      already_sent: boolean;
      previous_sent_at?: string | null;
      sent_at: string;
    }>(`${this.apiUrl}/orders/${orderId}/invoice-email`, body);
  }

  issueOrderFiscalInvoice(orderId: number): Observable<FiscalInvoicePublic> {
    return this.http.post<FiscalInvoicePublic>(`${this.apiUrl}/orders/${orderId}/fiscal-invoice/issue`, {});
  }

  /** Per-payer Factura prep for one payment leg (#443 F). */
  issuePaymentFiscalInvoice(orderId: number, paymentId: number): Observable<FiscalInvoicePublic> {
    return this.http.post<FiscalInvoicePublic>(
      `${this.apiUrl}/orders/${orderId}/payments/${paymentId}/fiscal-invoice/issue`,
      {},
    );
  }

  getPaymentFiscalInvoice(orderId: number, paymentId: number): Observable<FiscalInvoicePublic> {
    return this.http.get<FiscalInvoicePublic>(
      `${this.apiUrl}/orders/${orderId}/payments/${paymentId}/fiscal-invoice`,
    );
  }

  getOrderFiscalInvoice(orderId: number): Observable<FiscalInvoicePublic> {
    return this.http.get<FiscalInvoicePublic>(`${this.apiUrl}/orders/${orderId}/fiscal-invoice`);
  }

  /** Anulación (credit-note cancel) for an active fiscal alta — see docs/0018. */
  cancelOrderFiscalInvoice(orderId: number): Observable<FiscalInvoicePublic> {
    return this.http.post<FiscalInvoicePublic>(`${this.apiUrl}/orders/${orderId}/fiscal-invoice/cancel`, {});
  }

  getOrderTseTransaction(orderId: number): Observable<TseTransactionPublic> {
    return this.http.get<TseTransactionPublic>(`${this.apiUrl}/orders/${orderId}/tse-transaction`);
  }

  signOrderTseTransaction(orderId: number): Observable<TseTransactionPublic> {
    return this.http.post<TseTransactionPublic>(`${this.apiUrl}/orders/${orderId}/tse-transaction/sign`, {});
  }

  exportTseDsfinvk(from: string, to: string): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.apiUrl}/tenant/tse/dsfinvk-export`, {
      params: { from, to },
    });
  }

  setOrderStaffUrgent(orderId: number, urgent: boolean): Observable<{ order_id: number; staff_urgent: boolean }> {
    return this.http.put<{ order_id: number; staff_urgent: boolean }>(
      `${this.apiUrl}/orders/${orderId}/staff-urgent`,
      { urgent }
    );
  }

  /** Kitchen/bar: re-ping floor that ready food is waiting (#497). */
  sendOrderPickupNotice(orderId: number): Observable<{
    order_id: number;
    notified: boolean;
    cooldown_sec: number;
    assigned_waiter_id?: number | null;
    broadcast?: boolean;
  }> {
    return this.http.post<{
      order_id: number;
      notified: boolean;
      cooldown_sec: number;
      assigned_waiter_id?: number | null;
      broadcast?: boolean;
    }>(`${this.apiUrl}/orders/${orderId}/pickup-notice`, {});
  }

  // Billing customers (Factura)
  getBillingCustomers(search?: string): Observable<BillingCustomer[]> {
    const params = search != null && search.trim() !== '' ? { params: { search: search.trim() } } : {};
    return this.http.get<BillingCustomer[]>(`${this.apiUrl}/billing-customers`, params);
  }

  getBillingCustomer(id: number): Observable<BillingCustomer> {
    return this.http.get<BillingCustomer>(`${this.apiUrl}/billing-customers/${id}`);
  }

  createBillingCustomer(data: {
    name: string;
    company_name?: string;
    tax_id?: string;
    address?: string;
    email?: string;
    phone?: string;
    birth_date?: string | null;
  }): Observable<BillingCustomer> {
    return this.http.post<BillingCustomer>(`${this.apiUrl}/billing-customers`, data);
  }

  updateBillingCustomer(id: number, data: Partial<BillingCustomer>): Observable<BillingCustomer> {
    return this.http.put<BillingCustomer>(`${this.apiUrl}/billing-customers/${id}`, data);
  }

  deleteBillingCustomer(id: number): Observable<void> {
    return this.http.delete<void>(`${this.apiUrl}/billing-customers/${id}`);
  }

  // Restaurant groups (multi-location)
  getRestaurantGroup(): Observable<RestaurantGroup | null> {
    return this.http.get<RestaurantGroup | null>(`${this.apiUrl}/restaurant-group`);
  }

  createRestaurantGroup(data: {
    name: string;
    share_products?: boolean;
    share_customers?: boolean;
  }): Observable<RestaurantGroup> {
    return this.http.post<RestaurantGroup>(`${this.apiUrl}/restaurant-group`, data);
  }

  updateRestaurantGroup(data: {
    name?: string;
    share_products?: boolean;
    share_customers?: boolean;
  }): Observable<RestaurantGroup> {
    return this.http.put<RestaurantGroup>(`${this.apiUrl}/restaurant-group`, data);
  }

  joinRestaurantGroup(joinCode: string): Observable<RestaurantGroup> {
    return this.http.post<RestaurantGroup>(`${this.apiUrl}/restaurant-group/join`, { join_code: joinCode });
  }

  leaveRestaurantGroup(): Observable<{ status: string }> {
    return this.http.post<{ status: string }>(`${this.apiUrl}/restaurant-group/leave`, {});
  }

  setRestaurantGroupHub(hubTenantId: number | null): Observable<RestaurantGroup> {
    return this.http.put<RestaurantGroup>(`${this.apiUrl}/restaurant-group/hub`, {
      hub_tenant_id: hubTenantId,
    });
  }

  listHubFulfillments(): Observable<HubFulfillment[]> {
    return this.http.get<HubFulfillment[]>(`${this.apiUrl}/hub-fulfillments`);
  }

  createOrderHubFulfillment(orderId: number, notes?: string | null): Observable<HubFulfillment> {
    return this.http.post<HubFulfillment>(`${this.apiUrl}/orders/${orderId}/hub-fulfillment`, {
      notes: notes ?? null,
    });
  }

  updateHubFulfillment(
    fulfillmentId: number,
    status: string,
    notes?: string | null
  ): Observable<HubFulfillment> {
    return this.http.patch<HubFulfillment>(`${this.apiUrl}/hub-fulfillments/${fulfillmentId}`, {
      status,
      notes: notes ?? null,
    });
  }

  resetItemStatus(orderId: number, itemId: number): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/${itemId}/reset-status`, {});
  }

  cancelOrderItemStaff(orderId: number, itemId: number, reason: string): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/${itemId}/cancel`, { reason });
  }

  updateOrderItemQuantityStaff(orderId: number, itemId: number, quantity: number): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/${itemId}`, { quantity });
  }

  /** Staff: quantity, notes, and/or line_modifiers (omit fields you do not change). */
  updateOrderItemStaff(
    orderId: number,
    itemId: number,
    body: {
      quantity?: number;
      notes?: string | null;
      line_modifiers?: OrderLineModifiers | Record<string, unknown> | null;
    },
  ): Observable<any> {
    return this.http.put(`${this.apiUrl}/orders/${orderId}/items/${itemId}`, body);
  }

  removeOrderItemStaff(orderId: number, itemId: number, reason?: string): Observable<any> {
    let url = `${this.apiUrl}/orders/${orderId}/items/${itemId}`;
    const params: string[] = [];
    if (reason) {
      params.push(`reason=${encodeURIComponent(reason)}`);
    }
    if (params.length > 0) {
      url += `?${params.join('&')}`;
    }
    return this.http.delete(url);
  }

  // Reports (sales / revenue analysis)
  getSalesReports(fromDate: string, toDate: string): Observable<SalesReport> {
    const params = { from_date: fromDate, to_date: toDate };
    return this.http.get<SalesReport>(`${this.apiUrl}/reports/sales`, { params });
  }

  getReportsExport(
    fromDate: string,
    toDate: string,
    format: 'csv' | 'xlsx',
    report: string,
    lang?: string | null,
  ): Observable<Blob> {
    const params: Record<string, string> = { from_date: fromDate, to_date: toDate, format, report };
    if (lang && lang.trim()) {
      params['lang'] = lang.trim();
    }
    return this.http.get(`${this.apiUrl}/reports/export`, {
      params,
      responseType: 'blob',
    });
  }

  /** Monthly per-staff attendance timesheet (XLSX). Requires `report:read`. */
  getReportsAttendanceExcel(
    year: number,
    month: number,
    staffIds?: number[] | null,
  ): Observable<Blob> {
    let params = new HttpParams().set('year', String(year)).set('month', String(month));
    if (staffIds?.length) {
      for (const id of staffIds) {
        params = params.append('staff_ids', String(id));
      }
    }
    return this.http.get(`${this.apiUrl}/reports/attendance-excel`, {
      params,
      responseType: 'blob',
    });
  }

  /** Spanish «registro horario» monthly workbook (.xlsx); one sheet per staff. Requires `report:read`. */
  getReportsAttendanceRegistroHorarioExcel(
    year: number,
    month: number,
    staffIds?: number[] | null,
  ): Observable<Blob> {
    let params = new HttpParams().set('year', String(year)).set('month', String(month));
    if (staffIds?.length) {
      for (const id of staffIds) {
        params = params.append('staff_ids', String(id));
      }
    }
    return this.http.get(`${this.apiUrl}/reports/attendance-registro-horario-excel`, {
      params,
      responseType: 'blob',
    });
  }

  // Public Menu (no auth). staffAccess: when set (from staff link), backend returns table_requires_pin false.
  getMenu(tableToken: string, staffAccess?: string): Observable<MenuResponse> {
    let params = new HttpParams();
    if (staffAccess) {
      params = params.set('staff_access', staffAccess);
    }
    return this.http.get<MenuResponse>(`${this.apiUrl}/menu/${tableToken}`, { params });
  }

  submitOrder(tableToken: string, order: OrderCreate): Observable<any> {
    return this.http.post(`${this.apiUrl}/menu/${tableToken}/order`, order, {
      withCredentials: true,
    });
  }

  getCurrentOrder(tableToken: string, sessionId?: string, forDisplay = false): Observable<any> {
    let params = new HttpParams();
    if (sessionId) {
      params = params.set('session_id', sessionId);
    }
    if (forDisplay) {
      params = params.set('for_display', 'true');
    }
    return this.http.get(`${this.apiUrl}/menu/${tableToken}/order`, { params });
  }

  /** Public customer display (#434): save invoice email on the active table order. */
  setOrderInvoiceEmail(
    tableToken: string,
    email: string,
  ): Observable<{ ok: boolean; invoice_email: string; order_id: number }> {
    return this.http.post<{ ok: boolean; invoice_email: string; order_id: number }>(
      `${this.apiUrl}/menu/${tableToken}/order/invoice-email`,
      { email },
    );
  }

  getTableCart(tableToken: string): Observable<TableCartResponse> {
    return this.http.get<TableCartResponse>(`${this.apiUrl}/menu/${tableToken}/cart`);
  }

  addTableCartItem(
    tableToken: string,
    body: {
      session_id: string;
      customer_name?: string;
      product_id: number;
      quantity?: number;
      notes?: string;
      source?: string;
      customization_answers?: Record<string, string | number | string[]>;
    }
  ): Observable<TableCartResponse> {
    return this.http.post<TableCartResponse>(`${this.apiUrl}/menu/${tableToken}/cart/items`, body);
  }

  updateTableCartItem(
    tableToken: string,
    lineId: string,
    body: { session_id: string; quantity?: number; notes?: string }
  ): Observable<TableCartResponse> {
    return this.http.put<TableCartResponse>(
      `${this.apiUrl}/menu/${tableToken}/cart/items/${encodeURIComponent(lineId)}`,
      body
    );
  }

  deleteTableCartItem(
    tableToken: string,
    lineId: string,
    sessionId: string
  ): Observable<TableCartResponse> {
    const params = new HttpParams().set('session_id', sessionId);
    return this.http.delete<TableCartResponse>(
      `${this.apiUrl}/menu/${tableToken}/cart/items/${encodeURIComponent(lineId)}`,
      { params }
    );
  }

  getOrderHistory(
    tableToken: string,
    sessionId: string,
    limit = 10,
  ): Observable<OrderHistoryItem[]> {
    const params = new HttpParams().set('limit', String(limit)).set('session_id', sessionId);
    return this.http.get<OrderHistoryItem[]>(`${this.apiUrl}/menu/${tableToken}/order-history`, {
      params,
      withCredentials: true,
    });
  }

  // Payments
  createPaymentIntent(
    orderId: number,
    tableToken: string | null,
    publicOrderToken?: string | null,
    method?: 'card' | 'crypto' | null,
    body?: {
      amount_cents?: number | null;
      order_item_ids?: number[] | null;
      guest_session_id?: string | null;
    } | null,
  ): Observable<any> {
    const params = new URLSearchParams();
    if (publicOrderToken) {
      params.set('public_order_token', publicOrderToken);
    } else if (tableToken) {
      params.set('table_token', tableToken);
    }
    if (method === 'crypto') {
      params.set('method', 'crypto');
    }
    const payload: Record<string, unknown> = {};
    if (body?.amount_cents != null) payload['amount_cents'] = body.amount_cents;
    if (body?.order_item_ids?.length) payload['order_item_ids'] = body.order_item_ids;
    if (body?.guest_session_id) payload['guest_session_id'] = body.guest_session_id;
    return this.http.post(
      `${this.apiUrl}/orders/${orderId}/create-payment-intent?${params.toString()}`,
      payload,
    );
  }

  confirmPayment(
    orderId: number,
    tableToken: string | null,
    paymentIntentId: string,
    publicOrderToken?: string | null,
  ): Observable<any> {
    const params = new URLSearchParams();
    params.set('payment_intent_id', paymentIntentId);
    if (publicOrderToken) {
      params.set('public_order_token', publicOrderToken);
    } else if (tableToken) {
      params.set('table_token', tableToken);
    }
    return this.http.post(
      `${this.apiUrl}/orders/${orderId}/confirm-payment?${params.toString()}`,
      {},
    );
  }

  createRevolutOrder(
    orderId: number,
    tableToken: string | null,
    publicOrderToken?: string | null,
  ): Observable<{ checkout_url: string; revolut_order_id: string; order_id: number }> {
    const params = new URLSearchParams();
    if (publicOrderToken) {
      params.set('public_order_token', publicOrderToken);
    } else if (tableToken) {
      params.set('table_token', tableToken);
    }
    return this.http.post<{ checkout_url: string; revolut_order_id: string; order_id: number }>(
      `${this.apiUrl}/orders/${orderId}/create-revolut-order?${params.toString()}`,
      {},
    );
  }

  confirmRevolutPayment(
    orderId: number,
    tableToken: string | null,
    publicOrderToken?: string | null,
  ): Observable<{ status: string; order_id: number }> {
    const params = new URLSearchParams();
    if (publicOrderToken) {
      params.set('public_order_token', publicOrderToken);
    } else if (tableToken) {
      params.set('table_token', tableToken);
    }
    return this.http.post<{ status: string; order_id: number }>(
      `${this.apiUrl}/orders/${orderId}/confirm-revolut-payment?${params.toString()}`,
      {},
    );
  }

  requestPayment(tableToken: string, orderId: number, paymentMethod: string, message?: string): Observable<any> {
    return this.http.post(`${this.apiUrl}/menu/${tableToken}/order/${orderId}/request-payment`, {
      payment_method: paymentMethod,
      message: message || null,
    });
  }

  callWaiter(tableToken: string, message?: string): Observable<any> {
    return this.http.post(`${this.apiUrl}/menu/${tableToken}/call-waiter`, {
      message: message || null,
    });
  }

  private tenantStripeKey = signal<string | null>(null);

  getStripePublishableKey(): string {
    // Use tenant-specific key if available, otherwise fallback to environment
    return this.tenantStripeKey() || environment.stripePublishableKey || '';
  }

  setTenantStripeKey(key: string | null): void {
    this.tenantStripeKey.set(key);
  }

  loadTenantStripeKey(): void {
    // Load tenant settings to get Stripe publishable key
    this.getTenantSettings().subscribe({
      next: (settings) => {
        this.tenantStripeKey.set(settings.stripe_publishable_key || null);
      },
      error: (err) => {
        console.error('Failed to load tenant Stripe key:', err);
        // Fallback to environment key
        this.tenantStripeKey.set(null);
      }
    });
  }

  applyTenantUiModulesFromSettings(settings: Pick<TenantSettings, 'ui_modules'> | null): void {
    const m = settings?.ui_modules;
    const next = { ...DEFAULT_TENANT_UI_MODULES };
    if (m && typeof m === 'object') {
      (Object.keys(DEFAULT_TENANT_UI_MODULES) as TenantUiModuleKey[]).forEach((k) => {
        if (typeof (m as Record<string, boolean>)[k] === 'boolean') {
          next[k] = (m as Record<string, boolean>)[k] as boolean;
        }
      });
    }
    this.tenantUiModules.set(next);
    this.tenantUiModulesResolved.set(true);
  }

  applyStaffHomeModeFromSettings(
    settings: Pick<TenantSettings, 'staff_home_mode'> | null | undefined
  ): void {
    this.staffHomeMode.set(normalizeStaffHomeMode(settings?.staff_home_mode));
  }

  /** For route guards: loads settings once per session (after login). */
  ensureTenantUiModulesLoaded(): Observable<void> {
    if (this.tenantUiModulesResolved()) {
      return of(void 0);
    }
    return this.getTenantSettings().pipe(
      map(() => void 0),
      catchError(() => {
        this.applyTenantUiModulesFromSettings(null);
        return of(void 0);
      })
    );
  }

  isUiModuleEnabled(moduleKey: TenantUiModuleKey): boolean {
    if (!this.tenantUiModulesResolved()) {
      return true;
    }
    return this.tenantUiModules()[moduleKey] !== false;
  }

  // Tenant Settings
  getTenantSettings(): Observable<TenantSettings> {
    return this.http.get<TenantSettings>(`${this.apiUrl}/tenant/settings`).pipe(
      tap((s) => {
        this.applyTenantUiModulesFromSettings(s);
        this.applyStaffHomeModeFromSettings(s);
        const n = typeof s?.name === 'string' ? s.name.trim() : '';
        this.tenantDisplayName.set(n || null);
      })
    );
  }

  updateTenantSettings(settings: Partial<TenantSettings>): Observable<TenantSettings> {
    return this.http.put<TenantSettings>(`${this.apiUrl}/tenant/settings`, settings).pipe(
      tap((s) => {
        this.applyTenantUiModulesFromSettings(s);
        this.applyStaffHomeModeFromSettings(s);
        if (typeof s?.name === 'string') {
          const n = s.name.trim();
          this.tenantDisplayName.set(n || null);
        }
      })
    );
  }

  /** Check DNS TXT / HTTP well-known proof for pending custom_domain (#574). */
  verifyTenantCustomDomain(): Observable<{
    ok: boolean;
    method: string;
    custom_domain: string | null;
    custom_domain_status: string;
    custom_domain_verified_at: string | null;
    custom_domain_txt_name: string | null;
    custom_domain_http_path: string | null;
  }> {
    return this.http.post<{
      ok: boolean;
      method: string;
      custom_domain: string | null;
      custom_domain_status: string;
      custom_domain_verified_at: string | null;
      custom_domain_txt_name: string | null;
      custom_domain_http_path: string | null;
    }>(`${this.apiUrl}/tenant/settings/custom-domain/verify`, {});
  }

  getOpeningHoursSchedule(): Observable<OpeningHoursScheduleResponse> {
    return this.http.get<OpeningHoursScheduleResponse>(`${this.apiUrl}/tenant/opening-hours/schedule`);
  }

  createOpeningHoursBaseline(body: {
    effective_from: string;
    opening_hours: string;
    note?: string | null;
  }): Observable<{ id: number }> {
    return this.http.post<{ id: number }>(`${this.apiUrl}/tenant/opening-hours/baselines`, body);
  }

  deleteOpeningHoursBaseline(id: number): Observable<{ status: string }> {
    return this.http.delete<{ status: string }>(`${this.apiUrl}/tenant/opening-hours/baselines/${id}`);
  }

  createOpeningHoursOverride(body: {
    date_from: string;
    date_to: string;
    closed: boolean;
    opening_hours?: string | null;
    note?: string | null;
  }): Observable<{ id: number }> {
    return this.http.post<{ id: number }>(`${this.apiUrl}/tenant/opening-hours/overrides`, body);
  }

  deleteOpeningHoursOverride(id: number): Observable<{ status: string }> {
    return this.http.delete<{ status: string }>(`${this.apiUrl}/tenant/opening-hours/overrides/${id}`);
  }

  /** Kitchen/Bar display: wait-time thresholds (minutes) for card color. */
  getKitchenStations(): Observable<KitchenStation[]> {
    return this.http.get<KitchenStation[]>(`${this.apiUrl}/tenant/kitchen-stations`);
  }

  createKitchenStation(body: KitchenStationCreate): Observable<KitchenStation> {
    return this.http.post<KitchenStation>(`${this.apiUrl}/tenant/kitchen-stations`, body);
  }

  updateKitchenStation(
    id: number,
    body: Partial<{ name: string; sort_order: number; display_route: 'kitchen' | 'bar' }>
  ): Observable<KitchenStation> {
    return this.http.put<KitchenStation>(`${this.apiUrl}/tenant/kitchen-stations/${id}`, body);
  }

  deleteKitchenStation(id: number): Observable<{ status: string; id: number }> {
    return this.http.delete<{ status: string; id: number }>(`${this.apiUrl}/tenant/kitchen-stations/${id}`);
  }

  getKitchenStationDefaults(): Observable<KitchenStationDefaults> {
    return this.http.get<KitchenStationDefaults>(`${this.apiUrl}/tenant/kitchen-station-defaults`);
  }

  updateKitchenStationDefaults(body: Partial<KitchenStationDefaults>): Observable<KitchenStationDefaults> {
    return this.http.put<KitchenStationDefaults>(`${this.apiUrl}/tenant/kitchen-station-defaults`, body);
  }

  getServiceRunSettings(): Observable<ServiceRunSettings> {
    return this.http.get<ServiceRunSettings>(`${this.apiUrl}/tenant/service-run`);
  }

  updateServiceRunSettings(
    body: Partial<{
      service_run_enabled: boolean;
      service_run_default_flow_id: number | null;
      seed_default_dinner: boolean;
    }>
  ): Observable<ServiceRunSettings> {
    return this.http.put<ServiceRunSettings>(`${this.apiUrl}/tenant/service-run`, body);
  }

  createServiceRunFlow(body: {
    name: string;
    enabled?: boolean;
    sort_order?: number;
  }): Observable<ServiceRunFlow> {
    return this.http.post<ServiceRunFlow>(`${this.apiUrl}/tenant/service-run/flows`, body);
  }

  updateServiceRunFlow(
    flowId: number,
    body: Partial<{ name: string; enabled: boolean; sort_order: number }>
  ): Observable<ServiceRunFlow> {
    return this.http.put<ServiceRunFlow>(`${this.apiUrl}/tenant/service-run/flows/${flowId}`, body);
  }

  replaceServiceRunSteps(
    flowId: number,
    steps: Array<Partial<ServiceRunStepDef> & { step_key: string; title: string }>
  ): Observable<ServiceRunFlow> {
    return this.http.put<ServiceRunFlow>(`${this.apiUrl}/tenant/service-run/flows/${flowId}/steps`, {
      steps,
    });
  }

  deleteServiceRunFlow(flowId: number): Observable<{ status: string; id: number }> {
    return this.http.delete<{ status: string; id: number }>(
      `${this.apiUrl}/tenant/service-run/flows/${flowId}`
    );
  }

  getTableServiceRun(tableId: number): Observable<ServiceRunState> {
    return this.http.get<ServiceRunState>(`${this.apiUrl}/tables/${tableId}/service-run`);
  }

  fulfillTableServiceRunStep(
    tableId: number,
    stepKey: string,
    body: { status: 'done' | 'skipped'; note?: string | null }
  ): Observable<ServiceRunState> {
    return this.http.post<ServiceRunState>(
      `${this.apiUrl}/tables/${tableId}/service-run/steps/${encodeURIComponent(stepKey)}`,
      body
    );
  }

  updateTableServiceRunOverride(
    tableId: number,
    service_run_flow_id: number | null
  ): Observable<{ table_id: number; service_run_flow_id: number | null }> {
    return this.http.put<{ table_id: number; service_run_flow_id: number | null }>(
      `${this.apiUrl}/tables/${tableId}/service-run-override`,
      { service_run_flow_id }
    );
  }

  getDeliveryIntegrationCatalog(): Observable<DeliveryProviderCatalogRow[]> {
    return this.http.get<DeliveryProviderCatalogRow[]>(`${this.apiUrl}/tenant/delivery-integrations/catalog`);
  }

  getDeliveryIntegrations(): Observable<DeliveryIntegrationPublic[]> {
    return this.http.get<DeliveryIntegrationPublic[]>(`${this.apiUrl}/tenant/delivery-integrations`);
  }

  upsertDeliveryIntegration(body: DeliveryIntegrationUpsert): Observable<DeliveryIntegrationPublic> {
    return this.http.put<DeliveryIntegrationPublic>(`${this.apiUrl}/tenant/delivery-integrations`, body);
  }

  testDeliveryIntegration(integrationId: number): Observable<{ ok: boolean; message: string }> {
    return this.http.post<{ ok: boolean; message: string }>(
      `${this.apiUrl}/tenant/delivery-integrations/${integrationId}/test`,
      {}
    );
  }

  getDeliveryMappings(integrationId: number): Observable<DeliveryCatalogMappingRow[]> {
    return this.http.get<DeliveryCatalogMappingRow[]>(
      `${this.apiUrl}/tenant/delivery-integrations/${integrationId}/mappings`
    );
  }

  putDeliveryMappings(integrationId: number, mappings: DeliveryCatalogMappingRow[]): Observable<{ ok: boolean; count: number }> {
    return this.http.put<{ ok: boolean; count: number }>(
      `${this.apiUrl}/tenant/delivery-integrations/${integrationId}/mappings`,
      { mappings }
    );
  }

  getDeliveryIntegrationEvents(integrationId: number, limit = 50): Observable<DeliveryIntegrationEventRow[]> {
    return this.http.get<DeliveryIntegrationEventRow[]>(
      `${this.apiUrl}/tenant/delivery-integrations/${integrationId}/events`,
      { params: { limit: String(limit) } }
    );
  }

  getSocialCatalog(): Observable<SocialCatalogRow[]> {
    return this.http.get<SocialCatalogRow[]>(`${this.apiUrl}/tenant/social/catalog`);
  }

  getSocialConnections(): Observable<SocialConnectionPublic[]> {
    return this.http.get<SocialConnectionPublic[]>(`${this.apiUrl}/tenant/social/connections`);
  }

  postSocialMetaAuthorizeUrl(): Observable<{ authorize_url: string }> {
    return this.http.post<{ authorize_url: string }>(
      `${this.apiUrl}/tenant/social/oauth/meta/authorize-url`,
      {}
    );
  }

  disconnectSocialProvider(providerKey: string): Observable<{ ok: boolean }> {
    return this.http.delete<{ ok: boolean }>(
      `${this.apiUrl}/tenant/social/connections/${encodeURIComponent(providerKey)}`
    );
  }

  getSocialPosts(limit = 50): Observable<SocialPostPublic[]> {
    return this.http.get<SocialPostPublic[]>(`${this.apiUrl}/tenant/social/posts`, {
      params: { limit: String(limit) },
    });
  }

  createSocialPost(opts: {
    caption: string;
    channels: string[];
    publishNow: boolean;
    scheduleAtIso?: string;
    image: File;
  }): Observable<SocialPostPublic> {
    const fd = new FormData();
    fd.append('caption', opts.caption);
    fd.append('channels_json', JSON.stringify(opts.channels));
    fd.append('publish_now', opts.publishNow ? 'true' : 'false');
    if (opts.scheduleAtIso) {
      fd.append('schedule_at_iso', opts.scheduleAtIso);
    }
    fd.append('image', opts.image, opts.image.name);
    return this.http.post<SocialPostPublic>(`${this.apiUrl}/tenant/social/posts`, fd);
  }

  getNewsletterAudience(): Observable<NewsletterAudienceResponse> {
    return this.http.get<NewsletterAudienceResponse>(`${this.apiUrl}/tenant/newsletter/audience`);
  }

  getNewsletterCampaigns(limit = 50): Observable<NewsletterCampaignPublic[]> {
    return this.http.get<NewsletterCampaignPublic[]>(`${this.apiUrl}/tenant/newsletter/campaigns`, {
      params: { limit: String(limit) },
    });
  }

  createNewsletterCampaign(body: {
    subject: string;
    body_html: string;
    body_text?: string | null;
    audience_source: NewsletterAudienceSource;
    consent_confirmed: boolean;
    send_now: boolean;
    schedule_at?: string | null;
  }): Observable<NewsletterCampaignPublic> {
    return this.http.post<NewsletterCampaignPublic>(`${this.apiUrl}/tenant/newsletter/campaigns`, body);
  }

  cancelNewsletterCampaign(id: number): Observable<NewsletterCampaignPublic> {
    return this.http.post<NewsletterCampaignPublic>(
      `${this.apiUrl}/tenant/newsletter/campaigns/${id}/cancel`,
      {}
    );
  }

  sendNewsletterTest(body: {
    subject: string;
    body_html: string;
    body_text?: string | null;
    to_email?: string | null;
  }): Observable<{ ok: boolean; to_email: string }> {
    return this.http.post<{ ok: boolean; to_email: string }>(
      `${this.apiUrl}/tenant/newsletter/test-send`,
      body
    );
  }

  /** Settings → Email: send one SMTP test message to the current user. */
  sendTenantSmtpTestEmail(toEmail?: string | null): Observable<{ ok: boolean; to_email: string }> {
    const body = toEmail?.trim() ? { to_email: toEmail.trim() } : {};
    return this.http.post<{ ok: boolean; to_email: string }>(
      `${this.apiUrl}/tenant/settings/test-email`,
      body
    );
  }

  /** Settings → Email: send a sample reservation confirmation (layout + placeholders). */
  sendTenantReservationConfirmationTestEmail(body?: {
    to_email?: string | null;
    subject?: string | null;
    body?: string | null;
  }): Observable<{ ok: boolean; to_email: string }> {
    return this.http.post<{ ok: boolean; to_email: string }>(
      `${this.apiUrl}/tenant/settings/test-reservation-confirmation-email`,
      {
        to_email: body?.to_email?.trim() || undefined,
        subject: body?.subject ?? null,
        body: body?.body ?? null,
      }
    );
  }

  getKitchenDisplaySettings(): Observable<KitchenDisplaySettings> {
    return this.http.get<KitchenDisplaySettings>(`${this.apiUrl}/tenant/kitchen-display-settings`);
  }

  updateKitchenDisplaySettings(settings: Partial<KitchenDisplaySettings>): Observable<KitchenDisplaySettings> {
    return this.http.put<KitchenDisplaySettings>(
      `${this.apiUrl}/tenant/kitchen-display-settings`,
      settings
    );
  }

  getTaxes(currentOnly = true): Observable<Tax[]> {
    return this.http.get<Tax[]>(`${this.apiUrl}/taxes`, {
      params: { current_only: currentOnly }
    });
  }

  createTax(data: { name: string; rate_percent: number; valid_from: string; valid_to?: string | null }): Observable<Tax> {
    return this.http.post<Tax>(`${this.apiUrl}/taxes`, data);
  }

  updateTax(id: number, data: Partial<{ name: string; rate_percent: number; valid_from: string; valid_to: string | null }>): Observable<Tax> {
    return this.http.put<Tax>(`${this.apiUrl}/taxes/${id}`, data);
  }

  deleteTax(id: number): Observable<{ status: string; id: number }> {
    return this.http.delete<{ status: string; id: number }>(`${this.apiUrl}/taxes/${id}`);
  }

  uploadTenantLogo(file: File): Observable<TenantSettings> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<TenantSettings>(`${this.apiUrl}/tenant/logo`, formData);
  }

  deleteTenantLogo(): Observable<TenantSettings> {
    return this.http.delete<TenantSettings>(`${this.apiUrl}/tenant/logo`);
  }

  getTenantLogoUrl(logoFilename: string | null | undefined, tenantId: number | null | undefined): string | null {
    if (!logoFilename || !tenantId) return null;
    return `${this.apiUrl}/uploads/${tenantId}/logo/${logoFilename}`;
  }

  getTenantHeaderBackgroundUrl(filename: string | null | undefined, tenantId: number | null | undefined): string | null {
    if (!filename || !tenantId) return null;
    return `${this.apiUrl}/uploads/${tenantId}/header/${filename}`;
  }

  uploadTenantHeaderBackground(file: File): Observable<TenantSettings> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<TenantSettings>(`${this.apiUrl}/tenant/header-background`, formData);
  }

  deleteTenantHeaderBackground(): Observable<TenantSettings> {
    return this.http.delete<TenantSettings>(`${this.apiUrl}/tenant/header-background`);
  }

  /** List all tenants (public, no auth). For landing page tenant picker. */
  getPublicTenants(): Observable<TenantSummary[]> {
    return this.http.get<TenantSummary[]>(`${this.apiUrl}/public/tenants`);
  }

  /** Product-wide legal URLs from server config (landing, auth). Public, no auth. */
  getPublicLegalUrls(): Observable<PublicLegalUrls> {
    return this.http.get<PublicLegalUrls>(`${this.apiUrl}/public/legal-urls`);
  }

  /** Confirm a QR/menu token, or return QR-required hints for a printed table name. Public, no auth. */
  lookupPublicTable(q: string): Observable<PublicTableLookupResponse> {
    return this.http.get<PublicTableLookupResponse>(`${this.apiUrl}/public/table-lookup`, {
      params: { q },
    });
  }

  /** Landing demo: tenant 1 Take Away menu token. Public, no auth. */
  getPublicDemoTable(): Observable<PublicDemoTableResponse> {
    return this.http.get<PublicDemoTableResponse>(`${this.apiUrl}/public/demo-table`);
  }

  /** Get one tenant's public info (for book/menu branding). Public, no auth. */
  /** Public: list bookable seating zones (active floors with ≥1 table). */
  getReservationBookZones(tenantId: number): Observable<ReservationBookZonesResponse> {
    return this.http.get<ReservationBookZonesResponse>(
      `${this.apiUrl}/public/tenants/${tenantId}/reservation-book-zones`
    );
  }

  /** Public: LiveKit reservation agent availability for book CTA (#466). */
  getPublicReservationAgentStatus(tenantId: number): Observable<{
    enabled: boolean;
    channels: string[];
    actions: string[];
  }> {
    return this.http.get<{ enabled: boolean; channels: string[]; actions: string[] }>(
      `${this.apiUrl}/public/tenants/${tenantId}/reservation-agent`
    );
  }

  getPublicTenant(tenantRef: number | string): Observable<TenantSummary> {
    return this.http.get<TenantSummary>(`${this.apiUrl}/public/tenants/${tenantRef}`);
  }

  /**
   * Resolve current Host (or explicit host) to a tenant custom domain (#570).
   * 404 when platform host or no match.
   */
  resolvePublicHost(host?: string | null): Observable<{
    tenant_id: number;
    name: string;
    public_slug: string | null;
    custom_domain: string | null;
    public_menu_path: string;
    root_path?: string;
    public_layout_template?: string | null;
    storefront_nav_about?: boolean;
    storefront_nav_book?: boolean;
    storefront_nav_waitlist?: boolean;
  }> {
    let params = new HttpParams();
    const h = (host || '').trim();
    if (h) {
      params = params.set('host', h);
    }
    return this.http.get<{
      tenant_id: number;
      name: string;
      public_slug: string | null;
      custom_domain: string | null;
      public_menu_path: string;
      root_path?: string;
      public_layout_template?: string | null;
      storefront_nav_about?: boolean;
      storefront_nav_book?: boolean;
      storefront_nav_waitlist?: boolean;
    }>(`${this.apiUrl}/public/resolve-host`, { params });
  }

  /** Read-only grouped menu for a tenant (public marketing / QR menu page). */
  getPublicTenantMenu(
    tenantRef: number | string,
    lang?: string | null,
  ): Observable<PublicTenantMenuResponse> {
    let params = new HttpParams();
    const resolvedLang = (lang ?? this.language.getLanguage()).trim();
    if (resolvedLang) {
      params = params.set('lang', resolvedLang);
    }
    return this.http.get<PublicTenantMenuResponse>(
      `${this.apiUrl}/public/tenants/${tenantRef}/menu`,
      { params },
    );
  }

  submitPublicGuestFeedback(
    tenantId: number,
    body: {
      rating: number;
      comment?: string | null;
      contact_name?: string | null;
      contact_email?: string | null;
      contact_phone?: string | null;
      reservation_token?: string | null;
    },
  ): Observable<{ ok: boolean; id: number }> {
    return this.http.post<{ ok: boolean; id: number }>(
      `${this.apiUrl}/public/tenants/${tenantId}/guest-feedback`,
      body,
    );
  }

  getPublicCareers(tenantRef: number | string): Observable<PublicCareersInfo> {
    return this.http.get<PublicCareersInfo>(
      `${this.apiUrl}/public/tenants/${tenantRef}/careers`,
    );
  }

  requestCareersVerificationCode(
    tenantRef: number | string,
    email: string,
  ): Observable<{ ok: boolean; email_sent: boolean; message?: string; dev_code?: string }> {
    return this.http.post<{
      ok: boolean;
      email_sent: boolean;
      message?: string;
      dev_code?: string;
    }>(`${this.apiUrl}/public/tenants/${tenantRef}/careers/applications/request-code`, {
      email,
    });
  }

  confirmCareersVerificationCode(
    tenantRef: number | string,
    email: string,
    code: string,
  ): Observable<{ ok: boolean; submit_token: string }> {
    return this.http.post<{ ok: boolean; submit_token: string }>(
      `${this.apiUrl}/public/tenants/${tenantRef}/careers/applications/confirm-code`,
      { email, code },
    );
  }

  submitPublicCareerApplication(
    tenantRef: number | string,
    data: {
      name: string;
      email: string;
      phone: string;
      message?: string;
      cv?: File | null;
      submit_token: string;
    },
  ): Observable<{ ok: boolean; id: number; retention_days: number }> {
    const form = new FormData();
    form.append('name', data.name);
    form.append('email', data.email);
    form.append('phone', data.phone);
    form.append('submit_token', data.submit_token);
    if (data.message) form.append('message', data.message);
    if (data.cv) form.append('cv', data.cv, data.cv.name);
    return this.http.post<{ ok: boolean; id: number; retention_days: number }>(
      `${this.apiUrl}/public/tenants/${tenantRef}/careers/applications`,
      form,
    );
  }

  listCareerApplications(): Observable<CareerApplication[]> {
    return this.http.get<CareerApplication[]>(`${this.apiUrl}/tenant/careers/applications`);
  }

  updateCareerApplicationStatus(
    id: number,
    status: 'new' | 'contacted' | 'closed',
  ): Observable<CareerApplication> {
    return this.http.patch<CareerApplication>(
      `${this.apiUrl}/tenant/careers/applications/${id}`,
      { status },
    );
  }

  deleteCareerApplication(id: number): Observable<{ ok: boolean }> {
    return this.http.delete<{ ok: boolean }>(
      `${this.apiUrl}/tenant/careers/applications/${id}`,
    );
  }

  downloadCareerCv(id: number): Observable<Blob> {
    return this.http.get(`${this.apiUrl}/tenant/careers/applications/${id}/cv`, {
      responseType: 'blob',
    });
  }

  notifyAllCareerCandidates(body: {
    role_title: string;
    message?: string;
  }): Observable<{ ok: boolean; sent: number; failed: number; total: number }> {
    return this.http.post<{ ok: boolean; sent: number; failed: number; total: number }>(
      `${this.apiUrl}/tenant/careers/notify-all`,
      body,
    );
  }

  getPublicLoyaltyProgram(tenantId: number): Observable<LoyaltyProgramPublic> {
    return this.http.get<LoyaltyProgramPublic>(
      `${this.apiUrl}/public/tenants/${tenantId}/loyalty`,
    );
  }

  joinPublicLoyalty(
    tenantId: number,
    body: {
      display_name: string;
      email?: string;
      phone?: string;
      birthday_month?: number | null;
      birthday_day?: number | null;
      referral_code?: string | null;
    },
  ): Observable<{
    ok: boolean;
    membership: LoyaltyMembership;
    wallet?: LoyaltyWalletStatus;
    apple_pkpass_path?: string;
    google_save_url?: string;
  }> {
    return this.http.post<{
      ok: boolean;
      membership: LoyaltyMembership;
      wallet?: LoyaltyWalletStatus;
      apple_pkpass_path?: string;
      google_save_url?: string;
    }>(`${this.apiUrl}/public/tenants/${tenantId}/loyalty/join`, body);
  }

  /** Find existing membership by email or phone and return card token (#372). */
  recoverPublicLoyalty(
    tenantId: number,
    body: { email?: string; phone?: string },
  ): Observable<{
    ok: boolean;
    membership: LoyaltyMembership;
    wallet?: LoyaltyWalletStatus;
    apple_pkpass_path?: string;
    google_save_url?: string;
  }> {
    return this.http.post<{
      ok: boolean;
      membership: LoyaltyMembership;
      wallet?: LoyaltyWalletStatus;
      apple_pkpass_path?: string;
      google_save_url?: string;
    }>(`${this.apiUrl}/public/tenants/${tenantId}/loyalty/recover`, body);
  }

  getPublicLoyaltyApplePkpassUrl(memberToken: string): string {
    return `${this.apiUrl}/public/loyalty/members/${encodeURIComponent(memberToken)}/wallet/apple.pkpass`;
  }

  getPublicLoyaltyGoogleSave(memberToken: string): Observable<{
    ok: boolean;
    google_save_url: string;
  }> {
    return this.http.get<{ ok: boolean; google_save_url: string }>(
      `${this.apiUrl}/public/loyalty/members/${encodeURIComponent(memberToken)}/wallet/google`,
    );
  }

  getPublicLoyaltyBalance(memberToken: string): Observable<{
    membership: LoyaltyMembership;
    program: LoyaltyProgram | null;
    wallet?: LoyaltyWalletStatus;
  }> {
    return this.http.get<{
      membership: LoyaltyMembership;
      program: LoyaltyProgram | null;
      wallet?: LoyaltyWalletStatus;
    }>(`${this.apiUrl}/public/loyalty/members/${encodeURIComponent(memberToken)}`);
  }

  getLoyaltyProgram(): Observable<LoyaltyProgram> {
    return this.http.get<LoyaltyProgram>(`${this.apiUrl}/loyalty/program`);
  }

  updateLoyaltyProgram(body: Partial<LoyaltyProgram>): Observable<LoyaltyProgram> {
    return this.http.put<LoyaltyProgram>(`${this.apiUrl}/loyalty/program`, body);
  }

  listPromos(includeDisabled = true): Observable<PricePromotion[]> {
    let params = new HttpParams().set('include_disabled', String(includeDisabled));
    return this.http.get<PricePromotion[]>(`${this.apiUrl}/promos`, { params });
  }

  createPromo(body: Partial<PricePromotion> & {
    name: string;
    percent_off: number;
    category: string;
  }): Observable<PricePromotion> {
    return this.http.post<PricePromotion>(`${this.apiUrl}/promos`, body);
  }

  updatePromo(promoId: number, body: Partial<PricePromotion>): Observable<PricePromotion> {
    return this.http.put<PricePromotion>(`${this.apiUrl}/promos/${promoId}`, body);
  }

  deletePromo(promoId: number): Observable<{ ok: boolean; id: number; enabled: boolean }> {
    return this.http.delete<{ ok: boolean; id: number; enabled: boolean }>(
      `${this.apiUrl}/promos/${promoId}`,
    );
  }

  listLoyaltyMemberships(search?: string): Observable<LoyaltyMembership[]> {
    let params = new HttpParams();
    if (search?.trim()) {
      params = params.set('search', search.trim());
    }
    return this.http.get<LoyaltyMembership[]>(`${this.apiUrl}/loyalty/memberships`, {
      params,
    });
  }

  deleteLoyaltyMembership(membershipId: number): Observable<{ ok: boolean; id: number }> {
    return this.http.delete<{ ok: boolean; id: number }>(
      `${this.apiUrl}/loyalty/memberships/${membershipId}`,
    );
  }

  redeemLoyaltyOnOrder(
    orderId: number,
    body: { membership_id?: number; member_token?: string },
  ): Observable<{
    order_id: number;
    membership_id: number;
    units_redeemed: number;
    discount_cents: number;
    balance: number;
  }> {
    return this.http.post<{
      order_id: number;
      membership_id: number;
      units_redeemed: number;
      discount_cents: number;
      balance: number;
    }>(`${this.apiUrl}/orders/${orderId}/loyalty/redeem`, body);
  }

  setOrderLoyaltyMembership(
    orderId: number,
    loyalty_membership_id: number | null,
  ): Observable<{
    order_id: number;
    loyalty_membership_id: number | null;
    loyalty_discount_cents: number;
    loyalty_units_redeemed: number;
  }> {
    return this.http.put<{
      order_id: number;
      loyalty_membership_id: number | null;
      loyalty_discount_cents: number;
      loyalty_units_redeemed: number;
    }>(`${this.apiUrl}/orders/${orderId}/loyalty-membership`, { loyalty_membership_id });
  }

  getPrintBridgeStatus(): Observable<PrintBridgeStatus> {
    return this.http.get<PrintBridgeStatus>(`${this.apiUrl}/print-jobs/status`);
  }

  createPrintJob(body: {
    job_type: 'kitchen' | 'receipt';
    order_id?: number | null;
    printer_role?: string | null;
    payload?: Record<string, unknown> | null;
  }): Observable<PrintJobCreateResponse> {
    return this.http.post<PrintJobCreateResponse>(`${this.apiUrl}/print-jobs`, body);
  }

  createTestPrintJob(printerRole: 'kitchen' | 'bar' | 'receipt'): Observable<PrintJobCreateResponse> {
    return this.http.post<PrintJobCreateResponse>(`${this.apiUrl}/print-jobs/test`, {
      printer_role: printerRole,
    });
  }

  listPrintJobs(limit = 50, status?: string): Observable<PrintJob[]> {
    let params = new HttpParams().set('limit', String(limit));
    if (status?.trim()) {
      params = params.set('status', status.trim());
    }
    return this.http.get<PrintJob[]>(`${this.apiUrl}/print-jobs`, { params });
  }

  listPrintAgents(): Observable<PrintAgent[]> {
    return this.http.get<PrintAgent[]>(`${this.apiUrl}/tenant/print-agents`);
  }

  createPrintAgent(body: {
    device_id: string;
    display_name?: string;
  }): Observable<PrintAgent> {
    return this.http.post<PrintAgent>(`${this.apiUrl}/tenant/print-agents`, body);
  }

  revokePrintAgent(agentId: number): Observable<PrintAgent> {
    return this.http.delete<PrintAgent>(`${this.apiUrl}/tenant/print-agents/${agentId}`);
  }

  getMcpSettings(): Observable<McpSettings> {
    return this.http.get<McpSettings>(`${this.apiUrl}/tenant/mcp/settings`);
  }

  updateMcpSettings(body: {
    mcp_enabled?: boolean;
    mcp_admin_may_manage_keys?: boolean;
  }): Observable<McpSettings> {
    return this.http.put<McpSettings>(`${this.apiUrl}/tenant/mcp/settings`, body);
  }

  listMcpKeys(): Observable<McpKey[]> {
    return this.http.get<McpKey[]>(`${this.apiUrl}/tenant/mcp/keys`);
  }

  createMcpKey(body: { name: string; scope: string }): Observable<McpKey> {
    return this.http.post<McpKey>(`${this.apiUrl}/tenant/mcp/keys`, body);
  }

  rotateMcpKey(keyId: number, body?: { name?: string }): Observable<McpKey> {
    return this.http.post<McpKey>(`${this.apiUrl}/tenant/mcp/keys/${keyId}/rotate`, body || {});
  }

  revokeMcpKey(keyId: number): Observable<McpKey> {
    return this.http.delete<McpKey>(`${this.apiUrl}/tenant/mcp/keys/${keyId}`);
  }

  listMcpActivity(opts?: {
    limit?: number;
    key_id?: number;
  }): Observable<{ events: McpAuditEvent[]; count: number }> {
    const params: Record<string, string> = {};
    if (opts?.limit != null) params['limit'] = String(opts.limit);
    if (opts?.key_id != null) params['key_id'] = String(opts.key_id);
    return this.http.get<{ events: McpAuditEvent[]; count: number }>(
      `${this.apiUrl}/tenant/mcp/activity`,
      { params },
    );
  }

  submitPublicWaitingList(
    tenantId: number,
    body: WaitingListEntryCreate,
  ): Observable<WaitingListEntry> {
    return this.http.post<WaitingListEntry>(
      `${this.apiUrl}/public/tenants/${tenantId}/waiting-list`,
      body,
    );
  }

  listGuestFeedback(limit = 200): Observable<GuestFeedback[]> {
    return this.http.get<GuestFeedback[]>(`${this.apiUrl}/tenant/guest-feedback`, {
      params: { limit: String(limit) },
    });
  }

  getGuestFeedbackSummary(days = 90): Observable<GuestFeedbackSummary> {
    return this.http.get<GuestFeedbackSummary>(`${this.apiUrl}/tenant/guest-feedback/summary`, {
      params: { days: String(days) },
    });
  }

  exportGuestFeedbackCsv(days?: number | null): Observable<Blob> {
    const params: Record<string, string> = {};
    if (days != null && days > 0) {
      params['days'] = String(days);
    }
    return this.http.get(`${this.apiUrl}/tenant/guest-feedback/export`, {
      params,
      responseType: 'blob',
    });
  }

  /** Get token for WebSocket auth (legacy / non-browser clients). Staff UI uses the session cookie. */
  getWsToken(): Observable<{ access_token: string }> {
    return this.http.get<{ access_token: string }>(`${this.apiUrl}/ws-token`, {
      withCredentials: true,
    });
  }

  // WebSocket for real-time updates (restaurant owners only)
  connectWebSocket(): void {
    const user = this.getCurrentUser();
    if (!user || this.ws || this.wsAuthFailed) return;

    // Same-origin upgrade sends the HttpOnly access_token cookie. Do not put the JWT in the URL (#680).
    if (user.tenant_id != null) this.connectWebSocketWithToken(user.tenant_id, null);
  }

  private connectWebSocketWithToken(tenantId: number, token: string | null): void {
    if (this.ws || this.wsAuthFailed) return;

    let wsUrl = this.wsUrl;
    
    // Handle relative URLs (e.g. '/ws')
    if (wsUrl.startsWith('/')) {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      wsUrl = `${protocol}//${window.location.host}${wsUrl}`;
    }
    // Handle absolute HTTP URLs
    else if (wsUrl.startsWith('http://')) {
      wsUrl = wsUrl.replace('http://', 'ws://');
    } else if (wsUrl.startsWith('https://')) {
      wsUrl = wsUrl.replace('https://', 'wss://');
    }
    // Handle implicit protocol
    else if (!wsUrl.startsWith('ws://') && !wsUrl.startsWith('wss://')) {
      wsUrl = `ws://${wsUrl}`;
    }

    const base = `${wsUrl}/tenant/${tenantId}`;
    const wsEndpoint = token ? `${base}?token=${encodeURIComponent(token)}` : base;

    try {
      this.ws = new WebSocket(wsEndpoint);

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          const isReservation = data?.type && [
            'new_reservation', 'reservation_updated', 'reservation_status',
            'reservation_seated', 'reservation_finished', 'reservation_cancelled'
          ].includes(data.type);
          if (isReservation) {
            this.reservationUpdates.next(data);
          } else {
            this.orderUpdates.next(data);
          }
        } catch (e) {
          console.error('WebSocket parse error:', e);
        }
      };

      this.ws.onclose = (event) => {
        this.ws = null;
        if (!environment.production) {
          console.log(`WebSocket closed: code=${event.code}, reason="${event.reason || 'none'}", wasClean=${event.wasClean}`);
        }

        // Only reconnect if it wasn't a normal closure (code 1000)
        // Don't reconnect on authentication errors (code 1008) - latch so other pages don't spam (#532)
        if (event.code !== 1000 && event.code !== 1008) {
          if (!environment.production) {
            console.log('WebSocket will reconnect in 3 seconds...');
          }
          // Reconnect after 3 seconds
          setTimeout(() => this.connectWebSocket(), 3000);
        } else if (event.code === 1008) {
          this.wsAuthFailed = true;
          console.warn(
            'WebSocket auth failed (1008); live updates paused until logout/relogin.',
            event.reason || 'Invalid authentication token',
            'If HTTP still works, check that pos-ws-bridge and pos-back share the same SECRET_KEY.'
          );
        } else if (event.code === 1000) {
          if (!environment.production) {
            console.log('WebSocket closed normally');
          }
        }
      };

      this.ws.onerror = () => {
        // Browser fires error then close; avoid multi-line spam when auth will close with 1008 (#532)
        if (!environment.production && !this.wsAuthFailed) {
          console.warn('WebSocket error (see close event for code/reason); path:', `${wsUrl}/tenant/${tenantId}`);
        }
        this.ws?.close();
      };

      this.ws.onopen = () => {
        if (!environment.production) {
          console.log('WebSocket connection opened successfully');
          console.log('WebSocket path:', `${wsUrl}/tenant/${tenantId}`);
        }
      };
    } catch (error) {
      console.error('Failed to create WebSocket connection:', error);
      console.error('WebSocket path attempted:', `${wsUrl}/tenant/${tenantId}`);
    }
  }

  disconnectWebSocket(): void {
    this.wsAuthFailed = false;
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }

  // Providers
  getProviders(activeOnly: boolean = true): Observable<Provider[]> {
    const params = new HttpParams().set('active_only', activeOnly.toString());
    return this.http.get<Provider[]>(`${this.apiUrl}/providers`, { params });
  }

  getProvider(id: number): Observable<Provider> {
    return this.http.get<Provider>(`${this.apiUrl}/providers/${id}`);
  }

  createProvider(body: ProviderCreate): Observable<Provider> {
    return this.http.post<Provider>(`${this.apiUrl}/providers`, body);
  }

  patchPersonalProvider(providerId: number, body: PersonalProviderPatch): Observable<Provider> {
    return this.http.patch<Provider>(`${this.apiUrl}/providers/${providerId}`, body);
  }

  /** Create a product on a tenant-owned (personal) provider (admin/settings). */
  createProductForProvider(providerId: number, body: ProviderProductCreate): Observable<ProviderProduct> {
    return this.http.post<ProviderProduct>(`${this.apiUrl}/providers/${providerId}/products`, body);
  }

  // Catalog
  getCatalog(category?: string, subcategory?: string, search?: string): Observable<CatalogItem[]> {
    let params = new HttpParams();
    if (category) params = params.set('category', category);
    if (subcategory) params = params.set('subcategory', subcategory);
    if (search) params = params.set('search', search);
    return this.http.get<CatalogItem[]>(`${this.apiUrl}/catalog`, { params });
  }

  getCatalogItem(id: number): Observable<CatalogItem> {
    return this.http.get<CatalogItem>(`${this.apiUrl}/catalog/${id}`);
  }

  getCatalogCategories(): Observable<Record<string, string[]>> {
    return this.http.get<Record<string, string[]>>(`${this.apiUrl}/catalog/categories`);
  }

  createTenantSubcategory(category: string, name: string): Observable<Record<string, string[]>> {
    return this.http.post<Record<string, string[]>>(
      `${this.apiUrl}/tenant/subcategories`,
      { category, name },
    );
  }

  renameTenantSubcategory(
    category: string,
    oldName: string,
    newName: string,
  ): Observable<Record<string, string[]>> {
    return this.http.put<Record<string, string[]>>(
      `${this.apiUrl}/tenant/subcategories`,
      { category, old_name: oldName, new_name: newName },
    );
  }

  deleteTenantSubcategory(category: string, name: string): Observable<Record<string, string[]>> {
    return this.http.request<Record<string, string[]>>(
      'DELETE',
      `${this.apiUrl}/tenant/subcategories`,
      { body: { category, name } },
    );
  }

  // Provider Products
  /** List products for a given provider (admin/catalog). For provider-portal "my products" use getProviderProducts(). */
  listProviderProducts(providerId: number): Observable<ProviderProduct[]> {
    return this.http.get<ProviderProduct[]>(`${this.apiUrl}/providers/${providerId}/products`);
  }

  // Tenant Products
  getTenantProducts(activeOnly: boolean = true): Observable<TenantProduct[]> {
    const params = new HttpParams().set('active_only', activeOnly.toString());
    return this.http.get<TenantProduct[]>(`${this.apiUrl}/tenant-products`, { params });
  }

  createTenantProduct(catalogId: number, providerProductId?: number, name?: string, priceCents?: number, costCents?: number | null): Observable<TenantProduct> {
    const body: Record<string, unknown> = { catalog_id: catalogId };
    if (providerProductId) body['provider_product_id'] = providerProductId;
    if (name) body['name'] = name;
    if (priceCents !== undefined) body['price_cents'] = priceCents;
    if (costCents !== undefined && costCents !== null) body['cost_cents'] = costCents;
    return this.http.post<TenantProduct>(`${this.apiUrl}/tenant-products`, body);
  }

  updateTenantProduct(id: number, updates: TenantProductUpdate): Observable<TenantProduct> {
    return this.http.put<TenantProduct>(`${this.apiUrl}/tenant-products/${id}`, updates);
  }

  deleteTenantProduct(id: number): Observable<void> {
    return this.http.delete<void>(`${this.apiUrl}/tenant-products/${id}`);
  }

  // Translations
  getTranslations(entityType: string, entityId: number): Observable<{ entity_type: string; entity_id: number; translations: any }> {
    return this.http.get<{ entity_type: string; entity_id: number; translations: any }>(`${this.apiUrl}/i18n/${entityType}/${entityId}`);
  }

  updateTranslations(entityType: string, entityId: number, translations: any): Observable<{ message: string; updated: string[] }> {
    return this.http.put<{ message: string; updated: string[] }>(`${this.apiUrl}/i18n/${entityType}/${entityId}`, translations);
  }

  // User Management
  getUsers(): Observable<User[]> {
    return this.http.get<User[]>(`${this.apiUrl}/users`);
  }

  createUser(userData: UserCreate): Observable<User> {
    return this.http.post<User>(`${this.apiUrl}/users`, userData);
  }

  updateUser(userId: number, userData: UserUpdate): Observable<User> {
    return this.http.put<User>(`${this.apiUrl}/users/${userId}`, userData);
  }

  deleteUser(userId: number): Observable<{ message: string }> {
    return this.http.delete<{ message: string }>(`${this.apiUrl}/users/${userId}`);
  }

  listStaffContracts(): Observable<StaffContract[]> {
    return this.http.get<StaffContract[]>(`${this.apiUrl}/staff-contracts`);
  }

  getStaffContract(id: number): Observable<StaffContract> {
    return this.http.get<StaffContract>(`${this.apiUrl}/staff-contracts/${id}`);
  }

  createStaffContract(body: StaffContractCreate): Observable<StaffContract> {
    return this.http.post<StaffContract>(`${this.apiUrl}/staff-contracts`, body);
  }

  updateStaffContract(id: number, body: StaffContractUpdate): Observable<StaffContract> {
    return this.http.patch<StaffContract>(`${this.apiUrl}/staff-contracts/${id}`, body);
  }

  newStaffContractVersion(id: number): Observable<StaffContract> {
    return this.http.post<StaffContract>(`${this.apiUrl}/staff-contracts/${id}/new-version`, {});
  }

  uploadStaffContractDocument(id: number, file: File): Observable<StaffContract> {
    const fd = new FormData();
    fd.append('file', file, file.name);
    return this.http.post<StaffContract>(`${this.apiUrl}/staff-contracts/${id}/document`, fd);
  }

  downloadStaffContractDocument(id: number): Observable<Blob> {
    return this.http.get(`${this.apiUrl}/staff-contracts/${id}/document`, { responseType: 'blob' });
  }

  getStaffContractPrintHtml(id: number): Observable<string> {
    return this.http.get(`${this.apiUrl}/staff-contracts/${id}/print`, { responseType: 'text' });
  }

  listStaffContractTemplates(): Observable<StaffContractTemplate[]> {
    return this.http.get<StaffContractTemplate[]>(`${this.apiUrl}/staff-contract-templates`);
  }

  listStaffContractTemplatePresets(): Observable<StaffContractTemplatePreset[]> {
    return this.http.get<StaffContractTemplatePreset[]>(`${this.apiUrl}/staff-contract-templates/presets`);
  }

  importStaffContractTemplateFromPreset(body: {
    preset_id: number;
    template_key?: string | null;
  }): Observable<StaffContractTemplate> {
    return this.http.post<StaffContractTemplate>(
      `${this.apiUrl}/staff-contract-templates/import-preset`,
      body,
    );
  }

  createStaffContractTemplate(body: StaffContractTemplateCreate): Observable<StaffContractTemplate> {
    return this.http.post<StaffContractTemplate>(`${this.apiUrl}/staff-contract-templates`, body);
  }

  updateStaffContractTemplate(
    id: number,
    body: StaffContractTemplateUpdate,
  ): Observable<StaffContractTemplate> {
    return this.http.patch<StaffContractTemplate>(`${this.apiUrl}/staff-contract-templates/${id}`, body);
  }

  deleteStaffContractTemplate(id: number): Observable<{ ok: boolean }> {
    return this.http.delete<{ ok: boolean }>(`${this.apiUrl}/staff-contract-templates/${id}`);
  }

  /** Owner only: ZIP with tenant-export.json (secrets redacted server-side). */
  downloadTenantDataExport(): Observable<Blob> {
    return this.http.get(`${this.apiUrl}/tenant/data-export`, { responseType: 'blob' });
  }

  /** Owner only: irreversible delete of tenant and all data; session invalid after success. */
  purgeTenant(confirmTenantName: string): Observable<{ message: string; tenant_id: number }> {
    return this.http.post<{ message: string; tenant_id: number }>(`${this.apiUrl}/tenant/purge`, {
      confirm_tenant_name: confirmTenantName,
    });
  }

  // Working plan (schedule)
  getSchedule(fromDate: string, toDate: string): Observable<Shift[]> {
    const params = new HttpParams().set('from_date', fromDate).set('to_date', toDate);
    return this.http.get<Shift[]>(`${this.apiUrl}/schedule`, { params });
  }

  /** Whether the owner has unseen working plan updates (for '*' in sidebar). */
  getScheduleNotification(): Observable<{ has_updates: boolean }> {
    return this.http.get<{ has_updates: boolean }>(`${this.apiUrl}/schedule/notification`);
  }

  getShift(shiftId: number): Observable<Shift> {
    return this.http.get<Shift>(`${this.apiUrl}/schedule/${shiftId}`);
  }

  createShift(data: ShiftCreate): Observable<Shift> {
    return this.http.post<Shift>(`${this.apiUrl}/schedule`, data);
  }

  bulkCreateShifts(data: ShiftBulkCreate): Observable<ShiftBulkResult> {
    return this.http.post<ShiftBulkResult>(`${this.apiUrl}/schedule/bulk`, data);
  }

  /** Copy all shifts from source week (Mon start) to target week (Mon start). */
  copyScheduleWeek(body: ShiftWeekCopy): Observable<ShiftWeekCopyResult> {
    return this.http.post<ShiftWeekCopyResult>(`${this.apiUrl}/schedule/copy-week`, body);
  }

  /** Planned shift minutes vs clocked net minutes per staff per day (UTC day for actual). */
  getSchedulePlannedVsActual(
    fromDate: string,
    toDate: string,
    userId?: number | null,
  ): Observable<{ rows: PlannedVsActualRow[] }> {
    let params = new HttpParams().set('from_date', fromDate).set('to_date', toDate);
    if (userId != null) {
      params = params.set('user_id', String(userId));
    }
    return this.http.get<{ rows: PlannedVsActualRow[] }>(`${this.apiUrl}/schedule/planned-vs-actual`, {
      params,
    });
  }

  /** Planned vs clocked table for a date range as Excel (.xlsx); optional staff filter. */
  getSchedulePlannedVsActualExport(
    fromDate: string,
    toDate: string,
    lang: string,
    userId?: number | null,
  ): Observable<Blob> {
    let params = new HttpParams().set('from_date', fromDate).set('to_date', toDate);
    if (lang?.trim()) {
      params = params.set('lang', lang.trim());
    }
    if (userId != null) {
      params = params.set('user_id', String(userId));
    }
    return this.http.get(`${this.apiUrl}/schedule/planned-vs-actual/export`, {
      params,
      responseType: 'blob',
    });
  }

  /** Heuristic compliance checks (weekly hours, rest between shifts, yearly planned threshold). */
  getScheduleComplianceSummary(
    fromDate: string,
    toDate: string,
  ): Observable<{ warnings: ScheduleComplianceWarning[]; params: Record<string, number> }> {
    const params = new HttpParams().set('from_date', fromDate).set('to_date', toDate);
    return this.http.get<{ warnings: ScheduleComplianceWarning[]; params: Record<string, number> }>(
      `${this.apiUrl}/schedule/compliance-summary`,
      { params },
    );
  }

  updateShift(shiftId: number, data: ShiftUpdate): Observable<Shift> {
    return this.http.put<Shift>(`${this.apiUrl}/schedule/${shiftId}`, data);
  }

  deleteShift(shiftId: number): Observable<{ deleted: boolean; id: number }> {
    return this.http.delete<{ deleted: boolean; id: number }>(`${this.apiUrl}/schedule/${shiftId}`);
  }

  /** One worker's shifts for a calendar month as Excel (.xlsx). */
  getScheduleExport(userId: number, year: number, month: number, lang: string): Observable<Blob> {
    let params = new HttpParams()
      .set('user_id', String(userId))
      .set('year', String(year))
      .set('month', String(month));
    if (lang?.trim()) {
      params = params.set('lang', lang.trim());
    }
    return this.http.get(`${this.apiUrl}/schedule/export`, { params, responseType: 'blob' });
  }

  /** Users who may appear on the working plan (backend filters by schedulable roles; SCHEDULE_READ only). */
  getUsersForSchedule(): Observable<User[]> {
    return this.http.get<User[]>(`${this.apiUrl}/schedule/plan-users`);
  }

  /** Current open work session, or null. */
  getMyOpenWorkSession(): Observable<WorkSession | null> {
    return this.http.get<WorkSession | null>(`${this.apiUrl}/users/me/work-session`);
  }

  /** Whether venue QR and GPS are required for clock actions. */
  getMyClockQrStatus(): Observable<ClockQrStatus> {
    return this.http.get<ClockQrStatus>(`${this.apiUrl}/users/me/clock-qr-status`);
  }

  startMyWorkSession(payload?: WorkSessionClockPayload): Observable<WorkSession> {
    return this.http.post<WorkSession>(`${this.apiUrl}/users/me/work-session/start`, payload ?? {});
  }

  endMyWorkSession(payload?: WorkSessionClockPayload): Observable<WorkSession> {
    return this.http.post<WorkSession>(`${this.apiUrl}/users/me/work-session/end`, payload ?? {});
  }

  startMyWorkSessionBreak(): Observable<WorkSession> {
    return this.http.post<WorkSession>(`${this.apiUrl}/users/me/work-session/break/start`, {});
  }

  endMyWorkSessionBreak(payload?: WorkSessionClockPayload): Observable<WorkSession> {
    return this.http.post<WorkSession>(`${this.apiUrl}/users/me/work-session/break/end`, payload ?? {});
  }

  getMyWorkSessions(fromDate: string, toDate: string): Observable<WorkSession[]> {
    const params = new HttpParams().set('from_date', fromDate).set('to_date', toDate);
    return this.http.get<WorkSession[]>(`${this.apiUrl}/users/me/work-sessions`, { params });
  }

  /** Owner/admin: all staff attendance in range (UTC days by started_at). */
  getReportWorkSessions(fromDate: string, toDate: string, userId?: number): Observable<WorkSession[]> {
    let params = new HttpParams().set('from_date', fromDate).set('to_date', toDate);
    if (userId != null) {
      params = params.set('user_id', String(userId));
    }
    return this.http.get<WorkSession[]>(`${this.apiUrl}/reports/work-sessions`, { params });
  }

  /** Owner/admin: open clock sessions (on shift / on break). */
  getReportWorkSessionsLive(): Observable<WorkSession[]> {
    return this.http.get<WorkSession[]>(`${this.apiUrl}/reports/work-sessions/live`);
  }

  /** Owner/admin: generate venue clock QR token (returned once; also stored encrypted for re-download). */
  regenerateTenantClockQr(): Observable<{
    token: string;
    clock_qr_active: boolean;
    clock_qr_downloadable?: boolean;
  }> {
    return this.http.post<{
      token: string;
      clock_qr_active: boolean;
      clock_qr_downloadable?: boolean;
    }>(`${this.apiUrl}/tenant/settings/clock-qr/regenerate`, {});
  }

  /** Owner/admin: fetch plain venue clock QR token (decrypted server-side; Settings security). */
  getTenantClockQrToken(): Observable<{
    token: string;
    clock_qr_active: boolean;
    clock_qr_downloadable?: boolean;
  }> {
    return this.http.get<{
      token: string;
      clock_qr_active: boolean;
      clock_qr_downloadable?: boolean;
    }>(`${this.apiUrl}/tenant/settings/clock-qr/token`);
  }

  /** Owner/admin: disable venue clock QR requirement. */
  disableTenantClockQr(): Observable<{
    status: string;
    clock_qr_active: boolean;
    clock_qr_downloadable?: boolean;
  }> {
    return this.http.delete<{
      status: string;
      clock_qr_active: boolean;
      clock_qr_downloadable?: boolean;
    }>(`${this.apiUrl}/tenant/settings/clock-qr`);
  }

  /** Owner/admin: manual payroll correction (audit trail on server). */
  postReportWorkSessionAdjust(
    sessionId: number,
    body: { note?: string; started_at?: string | null; ended_at?: string | null },
  ): Observable<WorkSession> {
    return this.http.post<WorkSession>(`${this.apiUrl}/reports/work-sessions/${sessionId}/adjust`, body);
  }

  /** Changelog (CHANGELOG.md from project root, served by backend). */
  getChangelog(): Observable<string> {
    return this.http.get(`${this.apiUrl}/changelog`, { responseType: 'text' });
  }
}
