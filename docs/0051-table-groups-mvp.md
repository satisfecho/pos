# Table groups (join / unjoin) - behaviour

**Status (shipped):** Floor-plan **join / unjoin** on `/tables/canvas`, combined seat counts for seating, reservation pool capacity for joined sets, and **per-table QR tokens** (unchanged by join) are live. Treat this doc as the behavioural / operator reference - not an unfinished MVP plan. Distinct from restaurant multi-location groups ([0054-restaurant-groups.md](0054-restaurant-groups.md)).

## Staff

- Tables can be **joined** on the floor plan (`/tables/canvas`):
  - **Touch / drag (tablet primary):** Drag one table onto another until their footprints **actually overlap** in **floor canvas coordinates** (strict axis-aligned intersection for rectangle / booth / bar; circle / oval pairs use the same ellipse geometry as on the canvas-zoom/pan only change the view transform, not stored positions). Adjacent tables that are close but not overlapping do **not** open the dialog. Hold overlap briefly (~160 ms) so accidental joins while swiping past are unlikely; on release, confirm **Join** in the dialog. Backend errors (orders, reservations) surface in the banner as for the Join button. Dragging a **free** table onto a **joined** member expands that group.
  - **Select to join (tablet multi-table):** Tap **Select to join**, then tap each table (no Ctrl/Cmd). The count shows in the toolbar. Tap **Join tables** when two or more are selected. Tap **Done selecting** to exit. Use this for large parties (e.g. 6 tables) on a tablet.
  - **Desktop / accessibility:** **Ctrl+click** (⌘+click on Mac) still multi-selects on the same floor, then **Join tables**.
- **After a successful drag-to-join:** the moved table is **docked beside** its partner (small gap, no stacked overlap) and that layout is saved. Cancel or API failure still restores the pre-drag positions.
- **Joined visuals on the canvas:** purple stroke, dashed hull around the set, and a link line between members; combined seat count stays on each caption. Side panel still shows **Joined group: A + B**.
- **Layout stability (#480):** Join/overlap status hints live in a **fixed-height** strip above the floor tabs. The overlap warning is **hidden while dragging** a table and overlays in-place when shown, so insert/remove does not shift the canvas under the pointer (which previously caused join flicker).
- **Unjoin** clears the group; each table keeps its own name and QR token. On the canvas: select any member of the joined set, then click **Unjoin** in the top actions or in the side panel under **Joined group**.
- Join requires: same floor. By default **at most one** live party (active session, open kitchen order, or seated reservation) across the resulting set. Extra free tables can join that party. If several occupied tables must sit together (friends already seated), staff confirm **Join anyway**. That creates one seating group only. **Open orders stay on each table** (not transferred or merged). Staff can see all open orders under the joined set (`/staff/orders?table=…`). Still blocked: merging **two** existing groups without unjoin, or any table with a **booked** reservation. There is **no hard cap** on group size (e.g. 6 tables is fine).
- **Reservations:** seating uses **combined seat counts** for the group. A party can be seated at any member table; the group is one logical unit for conflicts (another booking cannot use a sibling table for the same overlap rules as today).
- **Reservation pool capacity** (`_reservable_capacity_for_tenant`): a joined set counts as **one** table unit with **sum(seat_count)**; if any member is busy for the slot, the **whole** group is excluded from the pool.

## Staff orders (`/staff/orders?table=...`)

- `?table=` scopes the list to that table **and** any **joined group members** (so a free table joined onto a live party still shows the party’s open order).
- When the scoped set has no order yet, staff use **Start order** (opens the staff menu link for that table). Valid `staff_access` can load the menu and place the first items even when that physical table session is still closed; the order POST re-activates the table. Staff links skip the guest name prompt and use the signed-in waiter's name; the guest marketing hero is hidden and a **Back to back-office** link returns to `/staff/orders`. Floor-plan **Open order** prefers a sibling's `active_order_id` when the selected joined table has none.
- **Several open orders on one table / group** (common when guests used separate phone sessions): banner **Combine N for payment** runs `POST /tables/{id}/combine-open-orders`. Line items move onto one target order; the others are soft-deleted. Staff then use normal **Pay now** / print Factura on the combined order (one payment, one bill). Refuses orders that already have payment legs or fiscal invoices. Prefer PIN / shared `active_order_id` going forward so new lines stay on one order.

## Customer menu / QR (`/menu/...`)

- Each physical table still has its **own** `table_token` and `table_id`. Joining does **not** merge customer sessions or orders across tokens. **Join anyway** (multiple occupied tables) also does **not** transfer pending items onto one order.
- Prefer directing guests to a **single** table’s QR for ordering after friends combine. If guests keep using different table links, they get **separate** `(table_id, session_id)` orders per `docs/0008-order-management-logic.md` - staff see both under the joined set by scope, not by automatic merging. (No automatic cross-token order merge - by design for now.)

