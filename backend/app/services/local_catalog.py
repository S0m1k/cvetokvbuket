"""Витрина из собственной БД — каталог и исполнение оплаченных заказов.

Клиентские инсталляции (CATALOG_SOURCE=local) не имеют вендорской Посифлоры:
каталог читается из наших таблиц (catalog_models), а оплаченный заказ
исполняется локально — букеты, строки состава и клиент создаются в этой же
БД, так что заказ сразу виден в админке. Формы ответов повторяют
app/services/posiflora.py, чтобы витрина (Next.js) не менялась.
"""

import json
import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.catalog_models import (
    Bouquet,
    Category,
    Customer,
    Specification,
    SpecificationImage,
    SpecificationWithVariants,
    Store,
)
from app.models import Order, OrderItem, OrderStatusHistory
from app.services.posiflora import RECIPES_GROUP_ID, slugify

# Ceiling shared with v1_sales._next_order_number — keeps the human-facing
# series continuous whichever side (admin or webhook) numbers the order first.
ORDER_NUMBER_CEILING = 100_000_000


# ---------- Каталог ----------

def _image_url(img) -> str | None:
    if img is None:
        return None
    return img.file_shop or img.file


def _spec_public(spec: Specification) -> dict:
    """Shape one specification the way the storefront Recipe type expects."""
    image_url = _image_url(spec.logo)
    image_urls = [
        u for u in (_image_url(si.image) for si in spec.gallery) if u
    ]
    if not image_urls and image_url:
        image_urls = [image_url]

    category_rel = None
    if spec.category_id:
        category_rel = {"data": {"type": "categories", "id": spec.category_id}}

    return {
        "id": spec.id,
        "type": "specifications",
        "attributes": {
            "title": spec.title,
            "description": spec.description,
            "status": spec.status,
            "public": spec.public,
            "minPrice": spec.min_price,
            "maxPrice": spec.max_price,
            "updatedAt": spec.updated_at.isoformat() if spec.updated_at else None,
        },
        "relationships": {"category": category_rel} if category_rel else {},
        "imageUrl": image_url,
        "imageUrls": image_urls,
    }


_SPEC_LOAD = (
    selectinload(Specification.logo),
    selectinload(Specification.gallery).selectinload(SpecificationImage.image),
    selectinload(Specification.variants).selectinload(
        SpecificationWithVariants.variant
    ),
    selectinload(Specification.variants).selectinload(
        SpecificationWithVariants.prices
    ),
)


async def get_recipes(db: AsyncSession, category_id: str | None = None) -> dict:
    """Все активные публичные рецепты, свежие сверху — как вендорская версия."""
    stmt = (
        select(Specification)
        .where(Specification.status == "on", Specification.public.is_(True))
        .options(*_SPEC_LOAD)
        .order_by(Specification.updated_at.desc())
    )
    if category_id:
        stmt = stmt.where(Specification.category_id == category_id)
    specs = (await db.execute(stmt)).scalars().all()
    data = [_spec_public(s) for s in specs]
    return {"data": data, "meta": {"total": len(data)}}


def _parse_qty(title: str | None) -> int | None:
    if not title:
        return None
    m = re.search(r"\d+", title)
    return int(m.group()) if m else None


def _default_price(swv: SpecificationWithVariants) -> int | None:
    """Authoritative variant price: default row (store NULL) first, else any."""
    active = [p for p in swv.prices if p.status == "on"]
    base = next((p for p in active if p.store_id is None), None)
    row = base or (active[0] if active else None)
    return row.price_value if row and row.price_value is not None else None


def _variants_public(spec: Specification) -> list[dict]:
    variants: list[dict] = []
    for swv in spec.variants:
        if swv.status != "on":
            continue
        price = _default_price(swv)
        if price is None:
            continue
        title = swv.variant.title if swv.variant else None
        variants.append(
            {
                "swvId": swv.id,
                "title": title,
                "qty": _parse_qty(title),
                "price": price,
                "isDefault": bool(swv.is_default),
            }
        )
    variants.sort(key=lambda v: (v["qty"] is None, v["qty"] or 0, v["price"] or 0))
    return variants


async def _load_spec(db: AsyncSession, recipe_id: str) -> Specification:
    spec = (
        await db.execute(
            select(Specification)
            .where(Specification.id == recipe_id)
            .options(*_SPEC_LOAD)
        )
    ).scalar_one_or_none()
    if spec is None:
        raise Exception(f"Recipe {recipe_id} not found")
    return spec


async def get_recipe(db: AsyncSession, recipe_id: str) -> dict:
    spec = await _load_spec(db, recipe_id)
    item = _spec_public(spec)
    item["included"] = {}
    item["variants"] = _variants_public(spec)
    return item


async def get_recipe_variant_prices(db: AsyncSession, recipe_id: str) -> dict:
    """{"prices": {swvId: rubles}, "default_swv_id"} — источник истины для
    пересчёта корзины на сервере (анти price-tamper)."""
    spec = await _load_spec(db, recipe_id)
    variants = _variants_public(spec)
    prices = {v["swvId"]: int(v["price"]) for v in variants if v["price"] is not None}
    default_swv_id = next((v["swvId"] for v in variants if v["isDefault"]), None)
    if default_swv_id is None and variants:
        default_swv_id = variants[0]["swvId"]
    return {"prices": prices, "default_swv_id": default_swv_id}


async def get_recipe_categories(db: AsyncSession) -> dict:
    cats = (
        (
            await db.execute(
                select(Category)
                .where(
                    Category.group_id == RECIPES_GROUP_ID,
                    Category.status == "on",
                    Category.deleted.is_(False),
                )
                .order_by(Category.position, Category.title)
            )
        )
        .scalars()
        .all()
    )
    result = []
    seen_slugs: dict[str, int] = {}
    for c in cats:
        # Root группы-заглушки «Рецепты» на витрине не место — как у вендора.
        if c.parent_id is None and (c.title or "").strip().lower() == "рецепты":
            continue
        base = c.slug or slugify(c.title)
        n = seen_slugs.get(base, 0)
        seen_slugs[base] = n + 1
        result.append(
            {
                "id": c.id,
                "type": "categories",
                "attributes": {
                    "title": c.title,
                    "slug": base if n == 0 else f"{base}-{n + 1}",
                    "position": c.position,
                },
            }
        )
    return {"data": result, "meta": {"total": len(result)}}


# ---------- Исполнение оплаченного заказа ----------

def _digits_phone(phone: str) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if digits.startswith("8") and len(digits) == 11:
        digits = "7" + digits[1:]
    return digits


async def _get_or_create_customer(db: AsyncSession, name: str, phone: str) -> Customer:
    normalized = _digits_phone(phone)
    customer = (
        await db.execute(select(Customer).where(Customer.phone == normalized))
    ).scalar_one_or_none()
    if customer is None and normalized != phone:
        customer = (
            await db.execute(select(Customer).where(Customer.phone == phone))
        ).scalar_one_or_none()
    if customer is None:
        customer = Customer(name=name or None, phone=normalized or phone)
        db.add(customer)
        await db.flush()
    elif name and not customer.name:
        customer.name = name
    return customer


async def _default_store(db: AsyncSession) -> Store | None:
    return (
        await db.execute(select(Store).order_by(Store.created_at))
    ).scalars().first()


async def _next_order_number(db: AsyncSession) -> int:
    current = (
        await db.execute(
            select(func.max(Order.order_number)).where(
                Order.order_number < ORDER_NUMBER_CEILING
            )
        )
    ).scalar_one()
    return int(current or 0) + 1


async def fulfill_paid_order(db: AsyncSession, order: Order) -> None:
    """Собрать CRM-заказ из stashed order_payload после CONFIRMED-оплаты.

    Локальный аналог отложенного posiflora_create_order: букеты по SWV,
    строки «Продуктов», клиент по телефону, номер заказа и первая запись
    истории статусов. Идемпотентность обеспечивает вызывающий вебхук
    (payment_status == "paid" повторно сюда не приводит). Не коммитит —
    транзакцией владеет вебхук.
    """
    args = json.loads(order.order_payload) if order.order_payload else {}
    items: list[dict] = args.get("items") or []

    store = await _default_store(db)
    customer = await _get_or_create_customer(
        db, args.get("customer_name") or order.customer_name, order.phone
    )

    if order.order_number is None:
        order.order_number = await _next_order_number(db)
    order.store_id = order.store_id or (store.id if store else None)
    order.customer_id = customer.id
    order.delivery_type = "delivery"
    order.delivery_city = args.get("city")
    order.delivery_street = args.get("street")
    order.delivery_house = args.get("house")
    order.delivery_apartment = args.get("apartment")
    order.due_date = args.get("delivery_date")
    if args.get("delivery_date") and args.get("delivery_time"):
        order.delivery_time_from = (
            f"{args['delivery_date']}T{args['delivery_time']}:00+03:00"
        )

    for item in items:
        qty = max(1, int(item.get("qty", 1)))
        price = int(item.get("price", 0))
        swv_id = item.get("swv_id")
        # SWV может быть уже удалён из каталога — заказ всё равно исполняем,
        # букет тогда остаётся без привязки к рецепту.
        swv_exists = False
        if swv_id:
            swv_exists = (
                await db.execute(
                    select(SpecificationWithVariants.id).where(
                        SpecificationWithVariants.id == swv_id
                    )
                )
            ).scalar_one_or_none() is not None
        for _ in range(qty):
            bouquet = Bouquet(
                title=item.get("title") or "Букет",
                status="created",
                amount=price,
                sale_amount=price,
                store_id=store.id if store else None,
                spec_with_variants_id=swv_id if swv_exists else None,
            )
            db.add(bouquet)
            await db.flush()
            db.add(
                OrderItem(
                    order_id=order.id,
                    kind="bouquet",
                    bouquet_id=bouquet.id,
                    title=bouquet.title,
                    unit_price=price,
                    quantity=1,
                )
            )

    db.add(OrderStatusHistory(order_id=order.id, status="new", worker_id=None))
