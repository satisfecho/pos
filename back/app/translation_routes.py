"""Staff i18n / translation CRUD (#627 / docs/0124 slice 5).

Paths stay under ``/i18n/{entity_type}/{entity_id}``. Permission-gated via
``TRANSLATION_READ`` / ``TRANSLATION_WRITE``. Behaviour matches the previous
handlers in ``main.py``.
"""

from __future__ import annotations

from typing import Annotated, Dict

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from . import models
from .db import get_session
from .permissions import Permission, require_permission
from .translation_service import TranslationService

router = APIRouter()

_ALLOWED_ENTITY_TYPES = ("tenant", "product", "tenant_product", "product_catalog")


def _validate_entity_access(
    session: Session,
    current_user: models.User,
    entity_type: str,
    entity_id: int,
) -> None:
    if entity_type not in _ALLOWED_ENTITY_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid entity type. Allowed: {', '.join(_ALLOWED_ENTITY_TYPES)}",
        )

    if entity_type in ("tenant", "product", "tenant_product"):
        if entity_type == "tenant" and entity_id != current_user.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        elif entity_type == "product":
            product = session.exec(
                select(models.Product).where(models.Product.id == entity_id)
            ).first()
            if not product or product.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=404, detail="Product not found")
        elif entity_type == "tenant_product":
            tp = session.exec(
                select(models.TenantProduct).where(models.TenantProduct.id == entity_id)
            ).first()
            if not tp or tp.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=404, detail="Product not found")


@router.get("/{entity_type}/{entity_id}")
def get_translations_for_entity(
    entity_type: str,
    entity_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TRANSLATION_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get all translations for a specific entity."""
    _validate_entity_access(session, current_user, entity_type, entity_id)

    translations = TranslationService.get_all_translations_for_entity(
        session, current_user.tenant_id, entity_type, entity_id
    )

    return {
        "entity_type": entity_type,
        "entity_id": entity_id,
        "translations": translations,
    }


@router.put("/{entity_type}/{entity_id}")
def update_translations_for_entity(
    entity_type: str,
    entity_id: int,
    translations: Dict[str, Dict[str, str]],  # {field: {lang: text}}
    current_user: Annotated[models.User, Depends(require_permission(Permission.TRANSLATION_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update translations for a specific entity."""
    _validate_entity_access(session, current_user, entity_type, entity_id)

    updated_fields = []
    for field, lang_translations in translations.items():
        for lang, text in lang_translations.items():
            # Skip empty strings (use None to delete)
            if text.strip() == "":
                continue

            TranslationService.set_translation(
                session,
                current_user.tenant_id,
                entity_type,
                entity_id,
                field,
                lang,
                text.strip(),
            )
            updated_fields.append(f"{field}.{lang}")

    session.commit()
    return {
        "message": f"Updated {len(updated_fields)} translations",
        "updated": updated_fields,
    }
