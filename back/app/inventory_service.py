"""
Inventory Service

Business logic for inventory management operations including:
- FIFO stock deduction
- Stock adjustments
- Purchase order receiving
- Recipe cost calculation
- Unit conversion
"""

from datetime import datetime, timezone
from decimal import Decimal

from sqlmodel import Session, select

from . import models
from .inventory_models import (
    InventoryBatch,
    InventoryItem,
    InventoryTransaction,
    ProductRecipe,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    TransactionType,
    TransferStatus,
    UnitOfMeasure,
    Warehouse,
    WarehouseStock,
    WarehouseTransfer,
    WarehouseTransferItem,
    WarehouseTransferItemCreate,
    convert_units,
    get_unit_type,
)


class InsufficientStockError(Exception):
    """Raised when there's not enough stock (warning only - allows negative)"""
    def __init__(self, item_name: str, required: Decimal, available: Decimal):
        self.item_name = item_name
        self.required = required
        self.available = available
        super().__init__(
            f"Low stock warning for {item_name}: needed {required}, available {available}"
        )


class NegativeStockNotAllowedError(Exception):
    """Raised when an operation would drive warehouse stock below zero and tenant forbids it."""
    def __init__(self, item_name: str, warehouse_name: str, required: Decimal, available: Decimal):
        self.item_name = item_name
        self.warehouse_name = warehouse_name
        self.required = required
        self.available = available
        super().__init__(
            f"Insufficient stock for {item_name} at {warehouse_name}: "
            f"needed {required}, available {available}"
        )


def tenant_allows_negative_stock(session: Session, tenant_id: int) -> bool:
    """Return tenant.inventory_allow_negative_stock (default False)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        return False
    return bool(getattr(tenant, "inventory_allow_negative_stock", False))


def get_warehouse_stock_qty(
    session: Session,
    warehouse_id: int,
    inventory_item_id: int,
) -> Decimal:
    """Current quantity at a warehouse for an item (0 if no row)."""
    row = session.exec(
        select(WarehouseStock)
        .where(WarehouseStock.warehouse_id == warehouse_id)
        .where(WarehouseStock.inventory_item_id == inventory_item_id)
    ).first()
    if not row or row.quantity is None:
        return Decimal("0")
    return Decimal(str(row.quantity))


def get_or_create_default_warehouse(session: Session, tenant_id: int) -> Warehouse:
    """Return the tenant's default warehouse, creating 'Main' if missing."""
    statement = (
        select(Warehouse)
        .where(Warehouse.tenant_id == tenant_id)
        .where(Warehouse.is_deleted == False)
        .where(Warehouse.is_default == True)
    )
    warehouse = session.exec(statement).first()
    if warehouse:
        return warehouse

    # Prefer any existing active warehouse; otherwise create Main.
    any_wh = session.exec(
        select(Warehouse)
        .where(Warehouse.tenant_id == tenant_id)
        .where(Warehouse.is_deleted == False)
        .order_by(Warehouse.id)
    ).first()
    if any_wh:
        any_wh.is_default = True
        any_wh.updated_at = datetime.now(timezone.utc)
        session.add(any_wh)
        session.flush()
        return any_wh

    warehouse = Warehouse(
        tenant_id=tenant_id,
        name="Main",
        code="MAIN",
        is_default=True,
        is_active=True,
    )
    session.add(warehouse)
    session.flush()
    return warehouse


def resolve_warehouse(
    session: Session,
    tenant_id: int,
    warehouse_id: int | None,
) -> Warehouse:
    """Resolve warehouse_id or fall back to the tenant default. Validates tenant scope."""
    if warehouse_id is None:
        return get_or_create_default_warehouse(session, tenant_id)

    warehouse = session.get(Warehouse, warehouse_id)
    if (
        not warehouse
        or warehouse.tenant_id != tenant_id
        or warehouse.is_deleted
        or not warehouse.is_active
    ):
        raise ValueError("Warehouse not found or inactive")
    return warehouse


def adjust_warehouse_stock(
    session: Session,
    *,
    tenant_id: int,
    warehouse_id: int,
    inventory_item_id: int,
    delta: Decimal,
) -> WarehouseStock:
    """Apply a signed quantity delta to warehouse_stock (creates row if missing)."""
    statement = (
        select(WarehouseStock)
        .where(WarehouseStock.warehouse_id == warehouse_id)
        .where(WarehouseStock.inventory_item_id == inventory_item_id)
    )
    row = session.exec(statement).first()
    if not row:
        row = WarehouseStock(
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            inventory_item_id=inventory_item_id,
            quantity=Decimal("0"),
        )
    row.quantity = (row.quantity or Decimal("0")) + delta
    row.updated_at = datetime.now(timezone.utc)
    session.add(row)
    return row


def set_default_warehouse(
    session: Session,
    tenant_id: int,
    warehouse_id: int,
) -> Warehouse:
    """Mark one warehouse as default; clear is_default on siblings."""
    warehouse = session.get(Warehouse, warehouse_id)
    if not warehouse or warehouse.tenant_id != tenant_id or warehouse.is_deleted:
        raise ValueError("Warehouse not found")

    siblings = session.exec(
        select(Warehouse)
        .where(Warehouse.tenant_id == tenant_id)
        .where(Warehouse.is_deleted == False)
    ).all()
    now = datetime.now(timezone.utc)
    for sibling in siblings:
        sibling.is_default = sibling.id == warehouse_id
        sibling.updated_at = now
        session.add(sibling)
    session.flush()
    return warehouse


def generate_po_number(session: Session, tenant_id: int) -> str:
    """Generate unique PO number: PO-YYYYMMDD-XXXX"""
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    prefix = f"PO-{today}-"
    
    # Find highest sequence for today
    statement = (
        select(PurchaseOrder)
        .where(PurchaseOrder.tenant_id == tenant_id)
        .where(PurchaseOrder.order_number.startswith(prefix))
        .order_by(PurchaseOrder.order_number.desc())
    )
    last_po = session.exec(statement).first()
    
    if last_po:
        try:
            last_seq = int(last_po.order_number.split("-")[-1])
            next_seq = last_seq + 1
        except ValueError:
            next_seq = 1
    else:
        next_seq = 1
    
    return f"{prefix}{next_seq:04d}"


def get_recipe_for_product(
    session: Session,
    product_id: int,
    tenant_id: int
) -> list[ProductRecipe]:
    """Get all recipe ingredients for a product"""
    statement = (
        select(ProductRecipe)
        .where(ProductRecipe.product_id == product_id)
        .where(ProductRecipe.tenant_id == tenant_id)
    )
    return list(session.exec(statement).all())


def convert_to_base_unit(
    quantity: Decimal,
    from_unit: UnitOfMeasure,
    item: InventoryItem
) -> Decimal:
    """Convert quantity to the item's base unit"""
    if from_unit == item.unit:
        return quantity
    return convert_units(quantity, from_unit, item.unit)


def deduct_from_batches_fifo(
    session: Session,
    inventory_item: InventoryItem,
    quantity_in_base_unit: Decimal,
    transaction_type: TransactionType,
    order_id: int | None = None,
    notes: str | None = None,
    created_by_id: int | None = None,
) -> list[InventoryTransaction]:
    """
    Deduct stock using FIFO from oldest batches.
    Allows negative stock (creates warning).
    Returns list of transactions created.
    """
    transactions = []
    remaining_to_deduct = quantity_in_base_unit
    
    # Get batches with remaining quantity, ordered by received_at (oldest first)
    statement = (
        select(InventoryBatch)
        .where(InventoryBatch.inventory_item_id == inventory_item.id)
        .where(InventoryBatch.quantity_remaining > 0)
        .order_by(InventoryBatch.received_at.asc())
    )
    batches = list(session.exec(statement).all())
    
    for batch in batches:
        if remaining_to_deduct <= 0:
            break
        
        # Amount to take from this batch
        take_from_batch = min(batch.quantity_remaining, remaining_to_deduct)
        
        # Update batch
        batch.quantity_remaining -= take_from_batch
        session.add(batch)
        
        # Create transaction for this batch usage
        new_balance = inventory_item.current_quantity - take_from_batch
        transaction = InventoryTransaction(
            tenant_id=inventory_item.tenant_id,
            inventory_item_id=inventory_item.id,
            batch_id=batch.id,
            transaction_type=transaction_type,
            quantity=-take_from_batch,  # Negative for deduction
            unit=inventory_item.unit,
            unit_cost_cents=batch.cost_per_unit_cents,
            total_cost_cents=int(take_from_batch * batch.cost_per_unit_cents),
            balance_after=new_balance,
            order_id=order_id,
            notes=notes,
            created_by_id=created_by_id,
        )
        session.add(transaction)
        transactions.append(transaction)
        
        # Update running balance
        inventory_item.current_quantity = new_balance
        remaining_to_deduct -= take_from_batch
    
    # If still have remaining to deduct (no more batches), allow negative stock
    if remaining_to_deduct > 0:
        new_balance = inventory_item.current_quantity - remaining_to_deduct
        transaction = InventoryTransaction(
            tenant_id=inventory_item.tenant_id,
            inventory_item_id=inventory_item.id,
            batch_id=None,  # No batch - negative stock
            transaction_type=transaction_type,
            quantity=-remaining_to_deduct,
            unit=inventory_item.unit,
            unit_cost_cents=inventory_item.average_cost_cents,  # Use average when no batch
            total_cost_cents=int(remaining_to_deduct * inventory_item.average_cost_cents),
            balance_after=new_balance,
            order_id=order_id,
            notes=f"{notes or ''} [NEGATIVE STOCK]".strip(),
            created_by_id=created_by_id,
        )
        session.add(transaction)
        transactions.append(transaction)
        inventory_item.current_quantity = new_balance
    
    session.add(inventory_item)
    return transactions


def deduct_inventory_for_order(
    session: Session,
    order: models.Order,
    tenant: models.Tenant,
    created_by_id: int | None = None,
) -> list[InventoryTransaction]:
    """
    Deduct inventory for all items in an order based on their recipes.
    Uses FIFO method. Allows negative stock with warning logging.
    Called within order creation transaction.
    """
    all_transactions = []
    
    for order_item in order.items:
        # Get recipe for this product
        recipe_items = get_recipe_for_product(
            session, order_item.product_id, tenant.id
        )
        
        for ingredient in recipe_items:
            # Load the inventory item
            inv_item = session.get(InventoryItem, ingredient.inventory_item_id)
            if not inv_item or inv_item.is_deleted:
                continue
            
            # Calculate quantity needed (with waste factor)
            quantity_per_product = ingredient.quantity_required
            waste_multiplier = 1 + (ingredient.waste_percentage / 100)
            quantity_needed = quantity_per_product * order_item.quantity * waste_multiplier
            
            # Convert to item's base unit if needed
            quantity_in_base = convert_to_base_unit(
                quantity_needed, ingredient.unit, inv_item
            )
            
            # Check for low stock (warning, not blocking)
            if inv_item.current_quantity < quantity_in_base:
                # Log warning but continue
                pass  # Could add logging here
            
            # Deduct using FIFO
            transactions = deduct_from_batches_fifo(
                session=session,
                inventory_item=inv_item,
                quantity_in_base_unit=quantity_in_base,
                transaction_type=TransactionType.sale,
                order_id=order.id,
                notes=f"Order #{order.id} - {order_item.product_name}",
                created_by_id=created_by_id,
            )
            all_transactions.extend(transactions)
    
    return all_transactions


def receive_goods(
    session: Session,
    purchase_order: PurchaseOrder,
    received_items: list[dict],  # [{purchase_order_item_id, quantity_received, unit_cost_cents?}]
    created_by_id: int,
    notes: str | None = None,
    warehouse_id: int | None = None,
) -> list[InventoryBatch]:
    """
    Receive goods against a Purchase Order.
    Creates inventory batches for FIFO tracking.
    Updates stock levels and PO status.
    Stock is attributed to warehouse_id (or the tenant default).
    """
    warehouse = resolve_warehouse(session, purchase_order.tenant_id, warehouse_id)
    batches_created = []
    all_fully_received = True
    
    for received in received_items:
        po_item = session.get(PurchaseOrderItem, received["purchase_order_item_id"])
        if not po_item or po_item.purchase_order_id != purchase_order.id:
            continue
        
        quantity_received = Decimal(str(received["quantity_received"]))
        unit_cost = received.get("unit_cost_cents") or po_item.unit_cost_cents
        
        # Update PO item received quantity
        po_item.quantity_received += quantity_received
        session.add(po_item)
        
        # Check if fully received
        if po_item.quantity_received < po_item.quantity_ordered:
            all_fully_received = False
        
        # Get the inventory item
        inv_item = session.get(InventoryItem, po_item.inventory_item_id)
        if not inv_item:
            continue
        
        # Convert received quantity to item's base unit
        quantity_in_base = convert_to_base_unit(
            quantity_received, po_item.unit, inv_item
        )
        # Convert cost to base unit cost
        if po_item.unit != inv_item.unit:
            conversion_factor = convert_units(
                Decimal("1"), po_item.unit, inv_item.unit
            )
            unit_cost_in_base = int(unit_cost / float(conversion_factor))
        else:
            unit_cost_in_base = unit_cost
        
        # Create batch for FIFO
        batch = InventoryBatch(
            tenant_id=purchase_order.tenant_id,
            inventory_item_id=inv_item.id,
            purchase_order_id=purchase_order.id,
            warehouse_id=warehouse.id,
            quantity_received=quantity_in_base,
            quantity_remaining=quantity_in_base,
            cost_per_unit_cents=unit_cost_in_base,
        )
        session.add(batch)
        session.flush()  # Get batch ID
        batches_created.append(batch)
        
        # Update inventory item stock
        old_quantity = inv_item.current_quantity
        new_quantity = old_quantity + quantity_in_base
        
        # Update weighted average cost
        if new_quantity > 0:
            total_old_value = old_quantity * inv_item.average_cost_cents
            total_new_value = quantity_in_base * unit_cost_in_base
            inv_item.average_cost_cents = int(
                (total_old_value + total_new_value) / new_quantity
            )
        
        inv_item.current_quantity = new_quantity
        inv_item.updated_at = datetime.now(timezone.utc)
        session.add(inv_item)

        adjust_warehouse_stock(
            session,
            tenant_id=purchase_order.tenant_id,
            warehouse_id=warehouse.id,
            inventory_item_id=inv_item.id,
            delta=quantity_in_base,
        )
        
        # Create transaction record
        transaction = InventoryTransaction(
            tenant_id=purchase_order.tenant_id,
            inventory_item_id=inv_item.id,
            batch_id=batch.id,
            warehouse_id=warehouse.id,
            transaction_type=TransactionType.purchase,
            quantity=quantity_in_base,  # Positive for addition
            unit=inv_item.unit,
            unit_cost_cents=unit_cost_in_base,
            total_cost_cents=int(quantity_in_base * unit_cost_in_base),
            balance_after=new_quantity,
            purchase_order_id=purchase_order.id,
            notes=notes or f"Received from PO {purchase_order.order_number}",
            created_by_id=created_by_id,
        )
        session.add(transaction)
    
    # Update PO status
    if all_fully_received:
        purchase_order.status = PurchaseOrderStatus.received
        purchase_order.received_date = datetime.now(timezone.utc)
    else:
        purchase_order.status = PurchaseOrderStatus.partially_received
    
    purchase_order.updated_at = datetime.now(timezone.utc)
    session.add(purchase_order)
    
    return batches_created


def adjust_stock(
    session: Session,
    inventory_item: InventoryItem,
    quantity: Decimal,
    unit: UnitOfMeasure,
    adjustment_type: TransactionType,
    notes: str | None = None,
    created_by_id: int | None = None,
    warehouse_id: int | None = None,
) -> InventoryTransaction:
    """
    Manual stock adjustment (add, subtract, or record waste).
    Attributed to warehouse_id (or the tenant default).
    Blocks warehouse qty below zero unless tenant.inventory_allow_negative_stock.
    """
    warehouse = resolve_warehouse(session, inventory_item.tenant_id, warehouse_id)

    # Convert to base unit
    quantity_in_base = convert_to_base_unit(quantity, unit, inventory_item)
    
    if adjustment_type == TransactionType.adjustment_add:
        # Addition
        new_quantity = inventory_item.current_quantity + quantity_in_base
        transaction_quantity = quantity_in_base  # Positive
        warehouse_delta = quantity_in_base
    elif adjustment_type in (TransactionType.adjustment_subtract, TransactionType.waste):
        # Subtraction or waste
        available = get_warehouse_stock_qty(session, warehouse.id, inventory_item.id)
        if quantity_in_base > available and not tenant_allows_negative_stock(
            session, inventory_item.tenant_id
        ):
            raise NegativeStockNotAllowedError(
                inventory_item.name or inventory_item.sku,
                warehouse.name,
                quantity_in_base,
                available,
            )
        new_quantity = inventory_item.current_quantity - quantity_in_base
        transaction_quantity = -quantity_in_base  # Negative
        warehouse_delta = -quantity_in_base
    else:
        raise ValueError(f"Invalid adjustment type: {adjustment_type}")
    
    # Update item
    inventory_item.current_quantity = new_quantity
    inventory_item.updated_at = datetime.now(timezone.utc)
    session.add(inventory_item)

    adjust_warehouse_stock(
        session,
        tenant_id=inventory_item.tenant_id,
        warehouse_id=warehouse.id,
        inventory_item_id=inventory_item.id,
        delta=warehouse_delta,
    )
    
    # Create transaction
    transaction = InventoryTransaction(
        tenant_id=inventory_item.tenant_id,
        inventory_item_id=inventory_item.id,
        batch_id=None,  # Manual adjustments don't use batches
        warehouse_id=warehouse.id,
        transaction_type=adjustment_type,
        quantity=transaction_quantity,
        unit=unit,
        unit_cost_cents=inventory_item.average_cost_cents,
        total_cost_cents=int(abs(quantity_in_base) * inventory_item.average_cost_cents),
        balance_after=new_quantity,
        notes=notes,
        created_by_id=created_by_id,
    )
    session.add(transaction)
    
    return transaction


def generate_transfer_number(session: Session, tenant_id: int) -> str:
    """Generate unique transfer number: TR-YYYYMMDD-XXXX"""
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    prefix = f"TR-{today}-"

    statement = (
        select(WarehouseTransfer)
        .where(WarehouseTransfer.tenant_id == tenant_id)
        .where(WarehouseTransfer.transfer_number.startswith(prefix))
        .order_by(WarehouseTransfer.transfer_number.desc())
    )
    last = session.exec(statement).first()
    if last:
        try:
            last_seq = int(last.transfer_number.split("-")[-1])
            next_seq = last_seq + 1
        except ValueError:
            next_seq = 1
    else:
        next_seq = 1
    return f"{prefix}{next_seq:04d}"


def _replace_transfer_items(
    session: Session,
    transfer: WarehouseTransfer,
    items: list[WarehouseTransferItemCreate],
    tenant_id: int,
) -> None:
    """Replace all lines on a draft transfer."""
    existing = list(
        session.exec(
            select(WarehouseTransferItem).where(
                WarehouseTransferItem.transfer_id == transfer.id
            )
        ).all()
    )
    for row in existing:
        session.delete(row)
    session.flush()

    for line in items:
        qty = Decimal(str(line.quantity))
        if qty <= 0:
            raise ValueError("Transfer line quantity must be positive")
        inv_item = session.get(InventoryItem, line.inventory_item_id)
        if not inv_item or inv_item.tenant_id != tenant_id or inv_item.is_deleted:
            raise ValueError(f"Inventory item {line.inventory_item_id} not found")
        session.add(
            WarehouseTransferItem(
                transfer_id=transfer.id,
                inventory_item_id=inv_item.id,
                quantity=qty,
                unit=line.unit,
                quantity_picked=Decimal("0"),
            )
        )


def create_warehouse_transfer(
    session: Session,
    *,
    tenant_id: int,
    from_warehouse_id: int,
    to_warehouse_id: int,
    items: list[WarehouseTransferItemCreate],
    created_by_id: int,
    notes: str | None = None,
) -> WarehouseTransfer:
    """Create a draft same-tenant warehouse transfer."""
    if from_warehouse_id == to_warehouse_id:
        raise ValueError("Source and destination warehouses must differ")
    if not items:
        raise ValueError("Transfer requires at least one line item")

    from_wh = resolve_warehouse(session, tenant_id, from_warehouse_id)
    to_wh = resolve_warehouse(session, tenant_id, to_warehouse_id)

    transfer = WarehouseTransfer(
        tenant_id=tenant_id,
        transfer_number=generate_transfer_number(session, tenant_id),
        status=TransferStatus.draft,
        from_warehouse_id=from_wh.id,
        to_warehouse_id=to_wh.id,
        notes=notes,
        created_by_id=created_by_id,
    )
    session.add(transfer)
    session.flush()
    _replace_transfer_items(session, transfer, items, tenant_id)
    session.flush()
    return transfer


def update_warehouse_transfer(
    session: Session,
    transfer: WarehouseTransfer,
    *,
    from_warehouse_id: int | None = None,
    to_warehouse_id: int | None = None,
    notes: str | None = None,
    items: list[WarehouseTransferItemCreate] | None = None,
    notes_set: bool = False,
) -> WarehouseTransfer:
    """Update a draft transfer. notes_set distinguishes omit vs clear."""
    if transfer.status != TransferStatus.draft:
        raise ValueError("Can only update transfers in draft status")

    tenant_id = transfer.tenant_id
    if from_warehouse_id is not None:
        transfer.from_warehouse_id = resolve_warehouse(
            session, tenant_id, from_warehouse_id
        ).id
    if to_warehouse_id is not None:
        transfer.to_warehouse_id = resolve_warehouse(
            session, tenant_id, to_warehouse_id
        ).id
    if transfer.from_warehouse_id == transfer.to_warehouse_id:
        raise ValueError("Source and destination warehouses must differ")
    if notes_set:
        transfer.notes = notes
    if items is not None:
        if not items:
            raise ValueError("Transfer requires at least one line item")
        _replace_transfer_items(session, transfer, items, tenant_id)

    transfer.updated_at = datetime.now(timezone.utc)
    session.add(transfer)
    session.flush()
    return transfer


def ship_warehouse_transfer(
    session: Session,
    transfer: WarehouseTransfer,
    created_by_id: int | None = None,
) -> WarehouseTransfer:
    """
    Ship a draft transfer: deduct source warehouse_stock, write transfer_out txs.
    Does not change inventory_item.current_quantity (in-transit until receive).
    """
    if transfer.status != TransferStatus.draft:
        raise ValueError("Only draft transfers can be shipped")

    lines = list(
        session.exec(
            select(WarehouseTransferItem).where(
                WarehouseTransferItem.transfer_id == transfer.id
            )
        ).all()
    )
    if not lines:
        raise ValueError("Transfer has no line items")

    from_wh = resolve_warehouse(session, transfer.tenant_id, transfer.from_warehouse_id)
    allow_neg = tenant_allows_negative_stock(session, transfer.tenant_id)

    for line in lines:
        inv_item = session.get(InventoryItem, line.inventory_item_id)
        if not inv_item or inv_item.tenant_id != transfer.tenant_id:
            raise ValueError(f"Inventory item {line.inventory_item_id} not found")
        qty_base = convert_to_base_unit(line.quantity, line.unit, inv_item)
        available = get_warehouse_stock_qty(session, from_wh.id, inv_item.id)
        if qty_base > available and not allow_neg:
            raise NegativeStockNotAllowedError(
                inv_item.name or inv_item.sku,
                from_wh.name,
                qty_base,
                available,
            )
        adjust_warehouse_stock(
            session,
            tenant_id=transfer.tenant_id,
            warehouse_id=from_wh.id,
            inventory_item_id=inv_item.id,
            delta=-qty_base,
        )
        session.add(
            InventoryTransaction(
                tenant_id=transfer.tenant_id,
                inventory_item_id=inv_item.id,
                batch_id=None,
                warehouse_id=from_wh.id,
                transaction_type=TransactionType.transfer_out,
                quantity=-qty_base,
                unit=inv_item.unit,
                unit_cost_cents=inv_item.average_cost_cents,
                total_cost_cents=int(qty_base * inv_item.average_cost_cents),
                balance_after=inv_item.current_quantity,
                notes=f"Transfer {transfer.transfer_number} shipped",
                created_by_id=created_by_id,
            )
        )

    transfer.status = TransferStatus.shipped
    transfer.shipped_at = datetime.now(timezone.utc)
    transfer.updated_at = datetime.now(timezone.utc)
    session.add(transfer)
    session.flush()
    return transfer


def receive_warehouse_transfer(
    session: Session,
    transfer: WarehouseTransfer,
    created_by_id: int | None = None,
) -> WarehouseTransfer:
    """
    Receive a shipped transfer: add destination warehouse_stock, write transfer_in txs.
    Tenant-wide current_quantity stays unchanged.
    """
    if transfer.status != TransferStatus.shipped:
        raise ValueError("Only shipped transfers can be received")

    lines = list(
        session.exec(
            select(WarehouseTransferItem).where(
                WarehouseTransferItem.transfer_id == transfer.id
            )
        ).all()
    )
    to_wh = resolve_warehouse(session, transfer.tenant_id, transfer.to_warehouse_id)

    for line in lines:
        inv_item = session.get(InventoryItem, line.inventory_item_id)
        if not inv_item or inv_item.tenant_id != transfer.tenant_id:
            raise ValueError(f"Inventory item {line.inventory_item_id} not found")
        qty_base = convert_to_base_unit(line.quantity, line.unit, inv_item)
        adjust_warehouse_stock(
            session,
            tenant_id=transfer.tenant_id,
            warehouse_id=to_wh.id,
            inventory_item_id=inv_item.id,
            delta=qty_base,
        )
        session.add(
            InventoryTransaction(
                tenant_id=transfer.tenant_id,
                inventory_item_id=inv_item.id,
                batch_id=None,
                warehouse_id=to_wh.id,
                transaction_type=TransactionType.transfer_in,
                quantity=qty_base,
                unit=inv_item.unit,
                unit_cost_cents=inv_item.average_cost_cents,
                total_cost_cents=int(qty_base * inv_item.average_cost_cents),
                balance_after=inv_item.current_quantity,
                notes=f"Transfer {transfer.transfer_number} received",
                created_by_id=created_by_id,
            )
        )

    transfer.status = TransferStatus.received
    transfer.received_at = datetime.now(timezone.utc)
    transfer.updated_at = datetime.now(timezone.utc)
    session.add(transfer)
    session.flush()
    return transfer


def cancel_warehouse_transfer(session: Session, transfer: WarehouseTransfer) -> WarehouseTransfer:
    """Cancel a draft transfer."""
    if transfer.status != TransferStatus.draft:
        raise ValueError("Only draft transfers can be cancelled")
    transfer.status = TransferStatus.cancelled
    transfer.updated_at = datetime.now(timezone.utc)
    session.add(transfer)
    session.flush()
    return transfer


def build_transfer_pick_list(session: Session, transfer: WarehouseTransfer) -> dict:
    """Thin WMS pick list for a warehouse transfer."""
    from_wh = session.get(Warehouse, transfer.from_warehouse_id)
    to_wh = session.get(Warehouse, transfer.to_warehouse_id)
    lines = []
    for item in transfer.items:
        inv = session.get(InventoryItem, item.inventory_item_id)
        available = get_warehouse_stock_qty(
            session, transfer.from_warehouse_id, item.inventory_item_id
        )
        lines.append({
            "transfer_item_id": item.id,
            "inventory_item_id": item.inventory_item_id,
            "sku": inv.sku if inv else None,
            "name": inv.name if inv else None,
            "quantity": float(item.quantity),
            "quantity_picked": float(item.quantity_picked or 0),
            "unit": item.unit.value if hasattr(item.unit, "value") else str(item.unit),
            "available_at_source": float(available),
            "warehouse_id": transfer.from_warehouse_id,
            "warehouse_name": from_wh.name if from_wh else None,
        })
    return {
        "kind": "transfer",
        "transfer_id": transfer.id,
        "transfer_number": transfer.transfer_number,
        "status": transfer.status.value,
        "from_warehouse_id": transfer.from_warehouse_id,
        "from_warehouse_name": from_wh.name if from_wh else None,
        "to_warehouse_id": transfer.to_warehouse_id,
        "to_warehouse_name": to_wh.name if to_wh else None,
        "lines": lines,
    }


def build_po_receive_pick_list(session: Session, purchase_order: PurchaseOrder) -> dict:
    """Thin WMS pick/put-away list for remaining PO receive qty."""
    lines = []
    for po_item in purchase_order.items:
        remaining = po_item.quantity_ordered - (po_item.quantity_received or Decimal("0"))
        if remaining <= 0:
            continue
        inv = session.get(InventoryItem, po_item.inventory_item_id)
        lines.append({
            "purchase_order_item_id": po_item.id,
            "inventory_item_id": po_item.inventory_item_id,
            "sku": inv.sku if inv else None,
            "name": inv.name if inv else None,
            "quantity": float(remaining),
            "quantity_ordered": float(po_item.quantity_ordered),
            "quantity_received": float(po_item.quantity_received or 0),
            "unit": po_item.unit.value if hasattr(po_item.unit, "value") else str(po_item.unit),
        })
    return {
        "kind": "purchase_order_receive",
        "purchase_order_id": purchase_order.id,
        "order_number": purchase_order.order_number,
        "status": purchase_order.status.value,
        "lines": lines,
    }


def update_transfer_picked_quantities(
    session: Session,
    transfer: WarehouseTransfer,
    updates: list[tuple[int, Decimal]],
) -> WarehouseTransfer:
    """Set quantity_picked on transfer lines (draft or shipped)."""
    if transfer.status not in (TransferStatus.draft, TransferStatus.shipped):
        raise ValueError("Can only update pick list on draft or shipped transfers")
    by_id = {item.id: item for item in transfer.items}
    for item_id, qty_picked in updates:
        item = by_id.get(item_id)
        if not item:
            raise ValueError(f"Transfer line {item_id} not found")
        qty = Decimal(str(qty_picked))
        if qty < 0:
            raise ValueError("quantity_picked cannot be negative")
        if qty > item.quantity:
            raise ValueError("quantity_picked cannot exceed transfer quantity")
        item.quantity_picked = qty
        session.add(item)
    transfer.updated_at = datetime.now(timezone.utc)
    session.add(transfer)
    session.flush()
    return transfer


def calculate_product_cost(
    session: Session,
    product_id: int,
    tenant_id: int,
) -> dict:
    """
    Calculate theoretical cost of a product based on its recipe.
    Uses FIFO costing (oldest batch costs first).
    """
    recipe_items = get_recipe_for_product(session, product_id, tenant_id)
    
    if not recipe_items:
        return {
            "product_id": product_id,
            "ingredients": [],
            "total_cost_cents": 0,
        }
    
    ingredients_cost = []
    total_cost = 0
    
    for recipe_item in recipe_items:
        inv_item = session.get(InventoryItem, recipe_item.inventory_item_id)
        if not inv_item:
            continue
        
        # Convert recipe quantity to base unit
        quantity_in_base = convert_to_base_unit(
            recipe_item.quantity_required,
            recipe_item.unit,
            inv_item
        )
        
        # Apply waste factor
        waste_multiplier = 1 + (recipe_item.waste_percentage / 100)
        effective_quantity = quantity_in_base * waste_multiplier
        
        # Calculate cost using average (for simplicity in estimates)
        ingredient_cost = int(effective_quantity * inv_item.average_cost_cents)
        
        ingredients_cost.append({
            "inventory_item_id": inv_item.id,
            "name": inv_item.name,
            "quantity": float(recipe_item.quantity_required),
            "unit": recipe_item.unit.value,
            "waste_percentage": float(recipe_item.waste_percentage),
            "cost_cents": ingredient_cost,
        })
        
        total_cost += ingredient_cost
    
    return {
        "product_id": product_id,
        "ingredients": ingredients_cost,
        "total_cost_cents": total_cost,
    }


def calculate_fifo_valuation(
    session: Session,
    tenant_id: int,
) -> dict:
    """
    Calculate total inventory value using FIFO method.
    Returns detailed breakdown by item.
    """
    statement = (
        select(InventoryItem)
        .where(InventoryItem.tenant_id == tenant_id)
        .where(InventoryItem.is_deleted == False)
        .where(InventoryItem.is_active == True)
    )
    items = session.exec(statement).all()
    
    valuation_items = []
    total_value = 0
    
    for item in items:
        # Get remaining batches for this item
        batch_statement = (
            select(InventoryBatch)
            .where(InventoryBatch.inventory_item_id == item.id)
            .where(InventoryBatch.quantity_remaining > 0)
            .order_by(InventoryBatch.received_at.asc())
        )
        batches = session.exec(batch_statement).all()
        
        # Calculate value from batches (FIFO)
        item_value = 0
        for batch in batches:
            batch_value = int(batch.quantity_remaining * batch.cost_per_unit_cents)
            item_value += batch_value
        
        # If negative stock (no batches but quantity < 0), use average cost
        if item.current_quantity < 0:
            item_value = int(item.current_quantity * item.average_cost_cents)
        
        valuation_items.append({
            "inventory_item_id": item.id,
            "sku": item.sku,
            "name": item.name,
            "unit": item.unit.value,
            "quantity": float(item.current_quantity),
            "fifo_value_cents": item_value,
        })
        
        total_value += item_value
    
    return {
        "as_of_date": datetime.now(timezone.utc).isoformat(),
        "items": valuation_items,
        "total_value_cents": total_value,
    }


def get_low_stock_items(
    session: Session,
    tenant_id: int,
) -> list[InventoryItem]:
    """Get all items at or below reorder level"""
    statement = (
        select(InventoryItem)
        .where(InventoryItem.tenant_id == tenant_id)
        .where(InventoryItem.is_deleted == False)
        .where(InventoryItem.is_active == True)
        .where(InventoryItem.current_quantity <= InventoryItem.reorder_level)
    )
    return list(session.exec(statement).all())
