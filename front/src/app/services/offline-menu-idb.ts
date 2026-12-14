/**
 * IndexedDB durable store for offline menu / take-away table cache (#461).
 * Product ids + names + price_cents only - never cardholder or fiscal data.
 * See docs/0063-offline-capable-client.md.
 */

export const OFFLINE_IDB_NAME = 'pos_offline_v1';
export const OFFLINE_IDB_STORE = 'menu_cache';
export const OFFLINE_IDB_KEY = 'staff_menu';

/** Slim open-table snapshot for offline add-item (#590). No card/fiscal data. */
export interface OfflineOpenOrderCache {
  order_id: number;
  table_id: number;
  table_name: string;
  status: string;
  fingerprint: string;
  items_summary: { product_name: string; quantity: number }[];
}

export interface OfflineMenuCacheRecord {
  tenant_id: number | null;
  products: { id: number; name: string; price_cents: number }[];
  take_away_table: { id: number; name: string } | null;
  /** Open dine-in / unpaid take-away tickets with active_order_id (#590). */
  open_orders?: OfflineOpenOrderCache[];
  updated_at: string;
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB unavailable'));
      return;
    }
    const req = indexedDB.open(OFFLINE_IDB_NAME, 1);
    req.onerror = () => reject(req.error ?? new Error('IndexedDB open failed'));
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(OFFLINE_IDB_STORE)) {
        db.createObjectStore(OFFLINE_IDB_STORE);
      }
    };
    req.onsuccess = () => resolve(req.result);
  });
}

export async function readOfflineMenuCache(): Promise<OfflineMenuCacheRecord | null> {
  try {
    const db = await openDb();
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(OFFLINE_IDB_STORE, 'readonly');
      const store = tx.objectStore(OFFLINE_IDB_STORE);
      const req = store.get(OFFLINE_IDB_KEY);
      req.onerror = () => reject(req.error ?? new Error('IndexedDB get failed'));
      req.onsuccess = () => {
        const val = req.result as OfflineMenuCacheRecord | undefined;
        resolve(val && typeof val === 'object' ? val : null);
      };
      tx.oncomplete = () => db.close();
    });
  } catch {
    return null;
  }
}

export async function writeOfflineMenuCache(cache: OfflineMenuCacheRecord): Promise<void> {
  try {
    const db = await openDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(OFFLINE_IDB_STORE, 'readwrite');
      const store = tx.objectStore(OFFLINE_IDB_STORE);
      const req = store.put(cache, OFFLINE_IDB_KEY);
      req.onerror = () => reject(req.error ?? new Error('IndexedDB put failed'));
      req.onsuccess = () => resolve();
      tx.oncomplete = () => db.close();
      tx.onerror = () => reject(tx.error ?? new Error('IndexedDB write tx failed'));
    });
  } catch {
    /* ignore quota / private mode */
  }
}
