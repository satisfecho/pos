"""Staff products CRUD + customization questions (#631 / docs/0124 slice 9a).

Paths stay under ``/products``. Permission-gated via ``PRODUCT_READ`` /
``PRODUCT_WRITE``. Image upload stays in ``main.py`` (shared optimize/raster
helpers). Behaviour matches the previous handlers in ``main.py``.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session, select

from . import inventory_models, models
from . import restaurant_groups as rg
from .course_pacing import normalize_course
from .db import get_session
from .kitchen_stations_util import validate_kitchen_station_belongs
from .permissions import Permission, require_permission
from .product_customization import (
    MAX_ABS_PRICE_DELTA_CENTS,
    choice_options_is_multi,
    parse_choice_option_entry,
)
from .product_pricing import price_cents_from_tenant_product_row
from .provider_images import (
    provider_product_stored_image_path,
    repair_product_image_filename,
)
from .rate_limits import admin_user_limit

router = APIRouter()


@router.get("")
def list_products(
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_READ))],
    session: Session = Depends(get_session),
) -> list[models.Product]:
    """List all products for the tenant.
    
    Returns all Product entries. Also:
    1. Creates Product entries for TenantProducts that don't have a linked Product entry
    2. Updates existing Product entries that are missing images but have a linked TenantProduct with provider_product
    """
    # Get all Product entries (own tenant + group-shared when enabled)
    product_tenant_ids = rg.accessible_product_tenant_ids(session, current_user.tenant_id)
    products = session.exec(
        select(models.Product).where(models.Product.tenant_id.in_(product_tenant_ids))
    ).all()
    
    # Get TenantProducts that don't have a linked Product entry
    tenant_products_without_product = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.tenant_id == current_user.tenant_id,
            models.TenantProduct.product_id.is_(None)
        )
    ).all()
    
    # Create Product entries for TenantProducts that don't have one
    for tp in tenant_products_without_product:
        # Get catalog item for category/subcategory
        catalog_item = session.exec(
            select(models.ProductCatalog).where(models.ProductCatalog.id == tp.catalog_id)
        ).first()
        
        # Get image from TenantProduct or provider product
        image_filename = tp.image_filename
        if not image_filename and tp.provider_product_id:
            # Try to get image from provider product
            provider_product = session.exec(
                select(models.ProviderProduct).where(models.ProviderProduct.id == tp.provider_product_id)
            ).first()
            if provider_product and provider_product.image_filename:
                provider = session.exec(
                    select(models.Provider).where(models.Provider.id == provider_product.provider_id)
                ).first()
                if provider:
                    image_filename = provider_product_stored_image_path(
                        provider.token, provider_product.image_filename
                    )

        sell_price = tp.price_cents
        if sell_price is None:
            sell_price = price_cents_from_tenant_product_row(session, tp)
        if sell_price is None:
            continue

        # Create Product entry
        product = models.Product(
            tenant_id=tp.tenant_id,
            name=tp.name,
            price_cents=sell_price,
            description=catalog_item.description if catalog_item else None,
            image_filename=image_filename,
            ingredients=tp.ingredients,
            category=catalog_item.category if catalog_item else None,
            subcategory=catalog_item.subcategory if catalog_item else None,
        )
        session.add(product)
        session.flush()  # Flush to get the ID
        session.refresh(product)
        
        # Link TenantProduct to the new Product
        tp.product_id = product.id
        session.add(tp)
        
        products.append(product)
    
    # Update existing Product entries that are missing images or descriptions
    updated_count = 0
    for product in products:
        # Find linked TenantProduct
        tenant_product = session.exec(
            select(models.TenantProduct).where(
                models.TenantProduct.product_id == product.id,
                models.TenantProduct.tenant_id == current_user.tenant_id
            )
        ).first()

        if tenant_product:
            # Backfill description from catalog if missing
            if not product.description and tenant_product.catalog_id:
                catalog_item = session.exec(
                    select(models.ProductCatalog).where(models.ProductCatalog.id == tenant_product.catalog_id)
                ).first()
                if catalog_item and catalog_item.description:
                    product.description = catalog_item.description
                    session.add(product)
                    updated_count += 1

            # Repair image only when missing/orphan; never overwrite valid custom uploads
            repaired = repair_product_image_filename(session, product, tenant_product)
            if repaired != product.image_filename:
                product.image_filename = repaired
                session.add(product)
                updated_count += 1
    
    # Commit all changes
    if tenant_products_without_product or updated_count > 0:
        session.commit()
        # Refresh products to get updated image_filename
        for product in products:
            session.refresh(product)
    
    return products


@router.post("")
def create_product(
    product: models.Product,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> models.Product:
    product.id = None
    product.image_filename = None
    product.tenant_id = current_user.tenant_id
    if product.tax_id:
        tax = session.get(models.Tax, product.tax_id)
        if not tax or tax.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=400, detail="Invalid tax")
    else:
        product.tax_id = None
    if product.category is not None:
        from .category_codes import normalize_product_category

        product.category = normalize_product_category(product.category)
    if getattr(product, "kitchen_station_id", None):
        try:
            validate_kitchen_station_belongs(
                session, product.kitchen_station_id, current_user.tenant_id
            )
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid kitchen station")
    if getattr(product, "stock_qty", 0) is not None and int(product.stock_qty) < 0:
        raise HTTPException(status_code=400, detail="stock_qty must be >= 0")
    if getattr(product, "stock_alert_level", 0) is not None and int(product.stock_alert_level) < 0:
        raise HTTPException(status_code=400, detail="stock_alert_level must be >= 0")
    if getattr(product, "expected_prep_minutes", None) is not None:
        try:
            epm = int(product.expected_prep_minutes)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="expected_prep_minutes must be an integer")
        if epm < 0:
            raise HTTPException(status_code=400, detail="expected_prep_minutes must be >= 0")
        product.expected_prep_minutes = epm
    product.stock_alert_enabled = bool(getattr(product, "stock_alert_enabled", False))
    product.stock_qty = int(getattr(product, "stock_qty", 0) or 0)
    product.stock_alert_level = int(getattr(product, "stock_alert_level", 0) or 0)
    product.skip_kitchen = bool(getattr(product, "skip_kitchen", False))
    product.course = normalize_course(getattr(product, "course", None))
    session.add(product)
    session.commit()
    session.refresh(product)
    from . import platform_activation as platform_activation_svc

    platform_activation_svc.claim_activation_event_best_effort(
        current_user.tenant_id, platform_activation_svc.EVENT_FIRST_MENU_ITEM
    )
    return product


@router.put("/{product_id}")
def update_product(
    product_id: int,
    product_update: models.ProductUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> models.Product:
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    if product_update.name is not None:
        product.name = product_update.name
    if product_update.price_cents is not None:
        product.price_cents = product_update.price_cents
    if product_update.cost_cents is not None:
        product.cost_cents = product_update.cost_cents
    if product_update.ingredients is not None:
        product.ingredients = product_update.ingredients
    if product_update.category is not None:
        from .category_codes import normalize_product_category

        product.category = normalize_product_category(product_update.category)
    if product_update.subcategory is not None:
        product.subcategory = product_update.subcategory
    if product_update.tax_id is not None:
        if product_update.tax_id:
            tax = session.get(models.Tax, product_update.tax_id)
            if not tax or tax.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=400, detail="Invalid tax")
        product.tax_id = product_update.tax_id or None
    if product_update.available_from is not None:
        product.available_from = product_update.available_from
    if product_update.available_until is not None:
        product.available_until = product_update.available_until

    pu = product_update.model_dump(exclude_unset=True)
    if "kitchen_station_id" in pu:
        val = pu["kitchen_station_id"]
        if val is None:
            product.kitchen_station_id = None
        else:
            try:
                validate_kitchen_station_belongs(session, int(val), current_user.tenant_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid kitchen station")
            product.kitchen_station_id = int(val)
    if "stock_alert_enabled" in pu:
        product.stock_alert_enabled = bool(pu["stock_alert_enabled"])
    if "stock_qty" in pu:
        qty = int(pu["stock_qty"] if pu["stock_qty"] is not None else 0)
        if qty < 0:
            raise HTTPException(status_code=400, detail="stock_qty must be >= 0")
        product.stock_qty = qty
    if "stock_alert_level" in pu:
        level = int(pu["stock_alert_level"] if pu["stock_alert_level"] is not None else 0)
        if level < 0:
            raise HTTPException(status_code=400, detail="stock_alert_level must be >= 0")
        product.stock_alert_level = level
    if "skip_kitchen" in pu:
        product.skip_kitchen = bool(pu["skip_kitchen"])
    if "course" in pu and pu["course"] is not None:
        product.course = normalize_course(pu["course"])
    if "expected_prep_minutes" in pu:
        val = pu["expected_prep_minutes"]
        if val is None or val == "":
            product.expected_prep_minutes = None
        else:
            try:
                epm = int(val)
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="expected_prep_minutes must be an integer")
            if epm < 0:
                raise HTTPException(status_code=400, detail="expected_prep_minutes must be >= 0")
            product.expected_prep_minutes = epm

    session.add(product)
    # Sync availability dates to linked TenantProduct(s) so customer menu stays consistent
    if product_update.available_from is not None or product_update.available_until is not None:
        linked = session.exec(
            select(models.TenantProduct).where(
                models.TenantProduct.product_id == product.id,
                models.TenantProduct.tenant_id == current_user.tenant_id,
            )
        ).all()
        for tp in linked:
            if product_update.available_from is not None:
                tp.available_from = product_update.available_from
            if product_update.available_until is not None:
                tp.available_until = product_update.available_until
            session.add(tp)
    session.commit()
    session.refresh(product)
    return product


def _clear_product_references_before_delete(
    session: Session,
    tenant_id: int,
    product_ids: list[int],
) -> None:
    """Unlink or remove rows that reference product before delete (DB FKs may lack ON DELETE)."""
    if not product_ids:
        return
    for tp in session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.tenant_id == tenant_id,
            models.TenantProduct.product_id.in_(product_ids),
        )
    ).all():
        session.delete(tp)
    for recipe in session.exec(
        select(inventory_models.ProductRecipe).where(
            inventory_models.ProductRecipe.tenant_id == tenant_id,
            inventory_models.ProductRecipe.product_id.in_(product_ids),
        )
    ).all():
        session.delete(recipe)
    for question in session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.tenant_id == tenant_id,
            models.ProductQuestion.product_id.in_(product_ids),
        )
    ).all():
        session.delete(question)


@router.delete("/all")
def delete_all_products(
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete every product for the current tenant."""
    products = session.exec(
        select(models.Product).where(models.Product.tenant_id == current_user.tenant_id)
    ).all()
    product_ids = [p.id for p in products if p.id is not None]
    count = len(products)
    _clear_product_references_before_delete(session, current_user.tenant_id, product_ids)
    for product in products:
        session.delete(product)
    session.commit()
    return {"status": "deleted", "count": count}


@router.delete("/{product_id}")
def delete_product(
    product_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    _clear_product_references_before_delete(session, current_user.tenant_id, [product_id])
    session.delete(product)
    session.commit()
    return {"status": "deleted", "id": product_id}



@router.get("/{product_id}/questions")
@admin_user_limit()
def list_product_questions(
    request: Request,
    response: Response,
    product_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List customization questions for a product (staff)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    questions = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        ).order_by(models.ProductQuestion.sort_order, models.ProductQuestion.id)
    ).all()
    return [
        {
            "id": q.id,
            "type": q.type.value if hasattr(q.type, "value") else str(q.type),
            "label": q.label,
            "options": q.options,
            "sort_order": q.sort_order,
            "required": q.required,
            "multi": (
                choice_options_is_multi(q.options)
                if q.type == models.ProductQuestionType.choice
                else False
            ),
        }
        for q in questions
    ]


def _normalize_choice_option_entry(entry: Any) -> str | dict:
    """
    Normalize one choice option: plain string (delta 0) or
    {"label": str, "price_delta_cents": int} when priced (#451).
    """
    label, delta = parse_choice_option_entry(entry)
    if not label:
        raise HTTPException(
            status_code=422,
            detail="choice option label cannot be empty",
        )
    if abs(delta) > MAX_ABS_PRICE_DELTA_CENTS:
        raise HTTPException(
            status_code=422,
            detail=f"price_delta_cents must be between -{MAX_ABS_PRICE_DELTA_CENTS} and {MAX_ABS_PRICE_DELTA_CENTS}",
        )
    if delta == 0:
        return label
    return {"label": label, "price_delta_cents": delta}


def _validate_product_question_options(
    qtype: models.ProductQuestionType, options: dict | list | None
) -> dict | list | None:
    """Normalize and validate options for choice / scale / text."""
    if qtype == models.ProductQuestionType.text:
        return None
    if qtype == models.ProductQuestionType.choice:
        if options is None:
            raise HTTPException(
                status_code=422,
                detail="choice questions require options as a non-empty list of strings or {choices, multi}",
            )
        if isinstance(options, list):
            opts = [_normalize_choice_option_entry(x) for x in options]
            opts = [o for o in opts if o]
            if not opts:
                raise HTTPException(
                    status_code=422,
                    detail="choice questions require at least one option",
                )
            return opts
        if isinstance(options, dict):
            multi = bool(options.get("multi"))
            raw_choices = options.get("choices")
            if not isinstance(raw_choices, list):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "choice options must be a list of strings/{label, price_delta_cents} "
                        "or {choices: [...], multi?: boolean}"
                    ),
                )
            opts = [_normalize_choice_option_entry(x) for x in raw_choices]
            opts = [o for o in opts if o]
            if not opts:
                raise HTTPException(
                    status_code=422,
                    detail="choice questions require at least one option in choices",
                )
            return {"choices": opts, "multi": multi}
        raise HTTPException(
            status_code=422,
            detail=(
                "choice options must be a JSON array of strings/{label, price_delta_cents} "
                "or {choices: [...], multi?: boolean}"
            ),
        )
    if qtype == models.ProductQuestionType.scale:
        if options is None or not isinstance(options, dict):
            raise HTTPException(
                status_code=422,
                detail='scale questions require options as {"min": int, "max": int}',
            )
        try:
            mn = int(options["min"])
            mx = int(options["max"])
        except (KeyError, TypeError, ValueError) as e:
            raise HTTPException(
                status_code=422,
                detail='scale options must be {"min": int, "max": int}',
            ) from e
        if mn >= mx:
            raise HTTPException(
                status_code=422, detail="scale min must be less than max"
            )
        return {"min": mn, "max": mx}
    return options


@router.post("/{product_id}/questions")
@admin_user_limit()
def create_product_question(
    request: Request,
    response: Response,
    product_id: int,
    body: models.ProductQuestionCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Add a customization question to a product (staff)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    lab = body.label.strip() if isinstance(body.label, str) else body.label
    if not lab:
        raise HTTPException(status_code=422, detail="label cannot be empty")
    opts = _validate_product_question_options(body.type, body.options)
    question = models.ProductQuestion(
        tenant_id=current_user.tenant_id,
        product_id=product_id,
        type=body.type,
        label=lab,
        options=opts,
        sort_order=body.sort_order,
        required=body.required,
    )
    session.add(question)
    session.commit()
    session.refresh(question)
    return {
        "id": question.id,
        "type": question.type.value if hasattr(question.type, "value") else str(question.type),
        "label": question.label,
        "options": question.options,
        "sort_order": question.sort_order,
        "required": question.required,
        "multi": (
            choice_options_is_multi(question.options)
            if question.type == models.ProductQuestionType.choice
            else False
        ),
    }


@router.patch("/{product_id}/questions/{question_id}")
@admin_user_limit()
def update_product_question(
    request: Request,
    response: Response,
    product_id: int,
    question_id: int,
    body: models.ProductQuestionUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update a customization question (staff)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    question = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.id == question_id,
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    old_type = question.type
    new_type = body.type if body.type is not None else question.type

    if body.label is not None:
        lab = body.label.strip()
        if not lab:
            raise HTTPException(status_code=422, detail="label cannot be empty")
        question.label = lab

    if body.sort_order is not None:
        question.sort_order = body.sort_order

    if body.required is not None:
        question.required = body.required

    if body.options is not None:
        question.options = _validate_product_question_options(new_type, body.options)
    elif body.type is not None and body.type != old_type:
        question.options = _validate_product_question_options(new_type, None)

    if body.type is not None:
        question.type = body.type

    session.add(question)
    session.commit()
    session.refresh(question)
    return {
        "id": question.id,
        "type": question.type.value if hasattr(question.type, "value") else str(question.type),
        "label": question.label,
        "options": question.options,
        "sort_order": question.sort_order,
        "required": question.required,
        "multi": (
            choice_options_is_multi(question.options)
            if question.type == models.ProductQuestionType.choice
            else False
        ),
    }


@router.delete("/{product_id}/questions/{question_id}")
@admin_user_limit()
def delete_product_question(
    request: Request,
    response: Response,
    product_id: int,
    question_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a customization question (staff)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    question = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.id == question_id,
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    session.delete(question)
    session.commit()
    return {"status": "deleted", "id": question_id}


@router.put("/{product_id}/questions/reorder")
@admin_user_limit()
def reorder_product_questions(
    request: Request,
    response: Response,
    product_id: int,
    body: models.ProductQuestionReorder,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> list[dict]:
    """Set sort_order from the given question id order (0, 1, 2, …)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    existing = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        )
    ).all()
    existing_ids = {q.id for q in existing if q.id is not None}
    if set(body.question_ids) != existing_ids:
        raise HTTPException(
            status_code=422,
            detail="question_ids must include every question for this product exactly once",
        )

    id_to_question = {q.id: q for q in existing if q.id is not None}
    for i, qid in enumerate(body.question_ids):
        id_to_question[qid].sort_order = i
        session.add(id_to_question[qid])
    session.commit()

    questions = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        ).order_by(models.ProductQuestion.sort_order, models.ProductQuestion.id)
    ).all()
    return [
        {
            "id": q.id,
            "type": q.type.value if hasattr(q.type, "value") else str(q.type),
            "label": q.label,
            "options": q.options,
            "sort_order": q.sort_order,
            "required": q.required,
        }
        for q in questions
    ]

