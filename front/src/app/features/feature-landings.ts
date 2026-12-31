/** Public feature landing slugs and i18n keys (shared by /features grid and /features/:slug). */
export interface FeatureLanding {
  slug: string;
  titleKey: string;
  descKey: string;
  /**
   * English SEO title/description fallback.
   * Live meta prefers FEATURE_DETAIL i18n HERO_TITLE / HERO_SUBTITLE per URL locale (#514).
   */
  seoTitle: string;
  seoDescription: string;
}

export interface FeatureCategory {
  id: string;
  titleKey: string;
  items: FeatureLanding[];
}

const item = (
  slug: string,
  key: string,
  seoTitle: string,
  seoDescription: string,
): FeatureLanding => ({
  slug,
  titleKey: `FEATURES_PAGE.FEAT_${key}_TITLE`,
  descKey: `FEATURES_PAGE.FEAT_${key}_DESC`,
  seoTitle,
  seoDescription,
});

/** Detail copy lives under FEATURE_DETAIL.ITEMS.<slug> in i18n files. */
export const FEATURE_CATEGORIES: FeatureCategory[] = [
  {
    id: 'use-cases',
    titleKey: 'FEATURES_PAGE.CAT_USE_CASES',
    items: [
      item(
        'cafe',
        'CAFE',
        'POS for cafes — Satisfecho',
        'Cafe POS with a QR menu, take-away orders, and kitchen tickets. Guests browse from their phone; staff keep counter service moving.',
      ),
      item(
        'restaurant',
        'RESTAURANT',
        'POS for full-service restaurants — Satisfecho',
        'Full-service restaurant POS with tables, reservations, table ordering, kitchen and bar displays, and split bills.',
      ),
      item(
        'food-truck',
        'FOOD_TRUCK',
        'POS for food trucks — Satisfecho',
        'Food truck POS with a QR menu, take-away collection, and kitchen tickets. Staff can queue cash sales during short outages.',
      ),
      item(
        'multi-location',
        'MULTI_LOCATION',
        'Multi-location restaurant POS — Satisfecho',
        'Link sister locations with restaurant groups. Each site keeps its own orders and staff; optionally share products or customers.',
      ),
    ],
  },
  {
    id: 'buyer-guides',
    titleKey: 'FEATURES_PAGE.CAT_BUYER_GUIDES',
    items: [
      item(
        'self-hosted-pos',
        'SELF_HOSTED_POS',
        'When to choose a self-hosted POS — Satisfecho',
        'Choose AGPLv3 self-host when you want to run Satisfecho POS on your own server, inspect the code, and keep restaurant data on infrastructure you control.',
      ),
      item(
        'free-restaurant-pos',
        'FREE_RESTAURANT_POS',
        'What to look for in a free restaurant POS — Satisfecho',
        'A free starting point should say what is free, what is paid, and who runs the servers. Satisfecho QR menu can start free; full POS is hosted paid or AGPLv3 self-host.',
      ),
      item(
        'offline-vs-cloud-pos',
        'OFFLINE_VS_CLOUD_POS',
        'Offline vs cloud restaurant POS — Satisfecho',
        'Satisfecho is a connected restaurant POS. Staff can queue cash take-away sales during short outages. It is not an offline-only POS.',
      ),
      item(
        'agplv3-self-host',
        'AGPLV3_SELF_HOST',
        'AGPLv3 self-hosting considerations — Satisfecho',
        'Self-host Satisfecho POS under AGPLv3: inspect and modify the source, run it on your servers, and offer corresponding source if you run a modified network service.',
      ),
    ],
  },
  {
    id: 'guest',
    titleKey: 'FEATURES_PAGE.CAT_GUEST',
    items: [
      item(
        'qr-menu',
        'QR_MENU',
        'QR menu for restaurants — Satisfecho',
        'Mobile QR menus for restaurants — no app install. Guests scan, browse dishes, and can continue to table ordering from their phone.',
      ),
      item(
        'table-ordering',
        'TABLE_ORDER',
        'QR menu and table ordering — Satisfecho',
        'Let guests order from their table with a QR or table code. Orders go straight to kitchen and bar displays.',
      ),
      item(
        'takeaway',
        'TAKEAWAY',
        'Take away & delivery ordering — Satisfecho',
        'Dedicated take-away flow for collection or home delivery — one menu, multiple channels.',
      ),
      item(
        'reservations',
        'RESERVATIONS',
        'Online reservations — Satisfecho',
        'Public booking pages with availability, confirmations, and optional prepayment for your restaurant.',
      ),
      item(
        'waitlist',
        'WAITLIST',
        'Waiting list — Satisfecho',
        'Queue guests when tables are full. Collect party size and phone, then notify when a table is ready.',
      ),
      item(
        'satisfecho-delivery',
        'SATISFECHO_DELIVERY',
        'Satisfecho Delivery — Satisfecho',
        'Online delivery with address, zone fees, payment, and order tracking for guests, staff, and couriers.',
      ),
      item(
        'payments',
        'PAYMENTS',
        'Online payments — Satisfecho',
        'Accept card payments at the table or when booking via Stripe and Revolut Checkout.',
      ),
      item(
        'split-bill',
        'SPLIT_BILL',
        'Split bill — Satisfecho',
        'Split one check by amount, by line, or by guest session — partial payments until the table is settled.',
      ),
      item(
        'order-comments',
        'ORDER_COMMENTS',
        'Order comments — Satisfecho',
        'Guests add notes per item or for the whole order — visible on kitchen, bar, and staff order cards.',
      ),
      item(
        'guest-feedback',
        'GUEST_FEEDBACK',
        'Guest feedback — Satisfecho',
        'Collect ratings and comments after visits to improve service and spot issues early.',
      ),
    ],
  },
  {
    id: 'operations',
    titleKey: 'FEATURES_PAGE.CAT_OPERATIONS',
    items: [
      item(
        'kitchen-display',
        'KITCHEN',
        'Kitchen display system — Satisfecho',
        'Restaurant kitchen display system (KDS): full-screen tickets filtered to food items for faster service.',
      ),
      item(
        'bar-display',
        'BAR',
        'Bar display — Satisfecho',
        'Separate bar screen for beverages and drinks-only tickets — keep bar and kitchen in sync.',
      ),
      item(
        'order-management',
        'ORDERS',
        'Order management — Satisfecho',
        'Staff dashboard to track, update, and complete orders across dine-in, take-away, and delivery.',
      ),
      item(
        'tables',
        'TABLES',
        'Tables & floor plan — Satisfecho',
        'Manage tables, seat counts, and a visual floor canvas for your dining room.',
      ),
      item(
        'join-tables',
        'JOIN_TABLES',
        'Join tables — Satisfecho',
        'Merge neighboring tables into one party on the floor canvas — shared covers and one bill path.',
      ),
      item(
        'my-shift',
        'MY_SHIFT',
        'My shift & time tracking — Satisfecho',
        'Staff clock in and out to record working hours on shift — simple time tracking for restaurants.',
      ),
    ],
  },
  {
    id: 'business',
    titleKey: 'FEATURES_PAGE.CAT_BUSINESS',
    items: [
      item(
        'products',
        'PRODUCTS',
        'Menu & products — Satisfecho',
        'Manage categories, dishes, prices, images, and modifiers in one menu editor.',
      ),
      item(
        'reports',
        'REPORTS',
        'Sales & revenue reports — Satisfecho',
        'Analyze sales, tips, and revenue trends over time — data for owners and managers.',
      ),
      item(
        'working-plan',
        'WORKING_PLAN',
        'Shift management — Satisfecho',
        'Plan kitchen, bar, and waiter shifts on a calendar or week view.',
      ),
      item(
        'inventory',
        'INVENTORY',
        'Inventory — Satisfecho',
        'Track stock, suppliers, purchase orders, and inventory reports.',
      ),
      item(
        'invoicing',
        'INVOICING',
        'Invoice customers — Satisfecho',
        'Billing customers plus Spain VeriFactu preparation (test mode). Live AEAT filing uses certified middleware when unlocked.',
      ),
      item(
        'tse',
        'TSE',
        'German TSE (KassenSichV preparation) — Satisfecho',
        'Optional per-tenant TSE test/live modes with signed transaction stubs and export preparation — not marketed as BSI-certified until production credentials are verified.',
      ),
      item(
        'contracts',
        'CONTRACTS',
        'Staff contracts — Satisfecho',
        'Store and manage staff employment contracts and templates.',
      ),
      item(
        'restaurant-groups',
        'RESTAURANT_GROUPS',
        'Restaurant groups — Satisfecho',
        'Link multiple locations with a join code and optionally share customers and products across the group.',
      ),
    ],
  },
  {
    id: 'platform',
    titleKey: 'FEATURES_PAGE.CAT_PLATFORM',
    items: [
      item(
        'provider-catalog',
        'PROVIDER',
        'Provider catalog — Satisfecho',
        'Supplier portal for shared product catalogs and provider-managed items.',
      ),
      item(
        'courier-portal',
        'COURIER',
        'Courier portal — Satisfecho',
        'Delivery staff sign in to view and manage delivery orders.',
      ),
      item(
        'users-roles',
        'USERS',
        'Users & roles — Satisfecho',
        'Invite staff with role-based access for admin, waiters, kitchen, and more.',
      ),
      item(
        'settings',
        'SETTINGS',
        'Settings & branding — Satisfecho',
        'Configure your restaurant, payments, languages, modules, and branding.',
      ),
      item(
        'guided-signup',
        'GUIDED_SIGNUP',
        'Guided signup — Satisfecho',
        'Multi-step onboarding collects address, starter menu, optional photos, and a QR for your public menu.',
      ),
      item(
        'saas-paywall',
        'SAAS_PAYWALL',
        'SaaS trial & paywall — Satisfecho',
        'Optionally require new restaurants to start a free trial or subscribe before using the staff app.',
      ),
      item(
        'platform-operator',
        'PLATFORM_OPERATOR',
        'Platform oversight — Satisfecho',
        'SaaS operators view tenant activity, contacts, and public page links from a dedicated platform portal.',
      ),
      item(
        'i18n',
        'I18N',
        'Multi-language — Satisfecho',
        'Guest and staff UI in multiple languages with per-tenant defaults.',
      ),
      item(
        'open-source',
        'OPEN_SOURCE',
        'Open-source restaurant POS — Satisfecho',
        'Self-host Satisfecho POS under AGPLv3 with no license fee, or use hosted Satisfecho. Inspect the code and keep your restaurant data.',
      ),
      item(
        'mcp-agents',
        'MCP_AGENTS',
        'MCP keys for restaurant owners — Satisfecho',
        'Optional per-tenant MCP keys so compatible clients can read selected reports and make limited menu updates. Default off; requires a restaurant-issued key.',
      ),
    ],
  },
];

export const FEATURE_LANDINGS: FeatureLanding[] = FEATURE_CATEGORIES.flatMap((c) => c.items);

const bySlug = new Map(FEATURE_LANDINGS.map((f) => [f.slug, f]));

export function getFeatureLanding(slug: string): FeatureLanding | undefined {
  return bySlug.get(slug);
}

export function featureDetailKey(slug: string, suffix: string): string {
  return `FEATURE_DETAIL.ITEMS.${slug}.${suffix}`;
}
