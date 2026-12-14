"""Link public orders to verified end-user Customer accounts (#585)."""

from __future__ import annotations

from app import models


def verified_customer_id(customer: models.Customer | None) -> int | None:
    """Return customer.id only when the account is email-verified; else None."""
    if customer is None or not bool(getattr(customer, "email_verified", False)):
        return None
    return customer.id


def maybe_link_verified_customer(
    order: models.Order,
    customer: models.Customer | None,
) -> bool:
    """Attach customer_id when email-verified and order not already linked.

    Guests and unverified accounts stay unlinked. Does not overwrite an existing link.
    Orders remain tenant-scoped via order.tenant_id; Customer accounts are global.
    """
    cid = verified_customer_id(customer)
    if cid is None or order.customer_id is not None:
        return False
    order.customer_id = cid
    return True
