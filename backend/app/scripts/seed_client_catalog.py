"""Заливка клиентского каталога из JSON в собственные таблицы CRM.

Usage:
    python -m app.scripts.seed_client_catalog seeds/cvetokvbuket/catalog.json \
        --assets-base-url https://example.ru/products

JSON — формат seeds/*/catalog.json (спарсенный таплинк): shop, categories,
products c ценами/описаниями/фото/вариантами. Скрипт идемпотентен: все id
детерминированы (uuid5 от исходного product_id), повторный запуск обновляет
записи на месте, ничего не дублируя.

Маппинг в модель каталога:
  категория            -> Category (group_id=RECIPES_GROUP_ID, slug)
  товар                -> Specification (public=on) + Image/SpecificationImage
  цена без вариантов   -> один SWV (variant NULL, is_default) + price
  варианты (цвет/аромат)-> SpecificationVariant на значение + SWV на каждое
  платная опция        -> дополнительный SWV «<база> + <опция>» (цена+доплата)
  предзаказ            -> строка «Только по предзаказу» в описании
"""

import argparse
import asyncio
import json
import uuid
from pathlib import Path

from sqlalchemy import select

import app.models  # noqa: F401 — регистрирует все таблицы (workers и пр.) для FK
from app.catalog_models import (
    Category,
    Image,
    Specification,
    SpecificationImage,
    SpecificationVariant,
    SpecificationVariantPrice,
    SpecificationWithVariants,
    Store,
)
from app.database import AsyncSessionLocal
from app.services.posiflora import RECIPES_GROUP_ID

_NS = uuid.uuid5(uuid.NAMESPACE_URL, "floree-client-seed")


def _sid(*parts) -> str:
    """Deterministic id — повторный сид попадает в те же строки."""
    return str(uuid.uuid5(_NS, ":".join(str(p) for p in parts)))


async def _upsert(db, model, pk: str, **fields):
    row = (await db.execute(select(model).where(model.id == pk))).scalar_one_or_none()
    if row is None:
        row = model(id=pk, **fields)
        db.add(row)
    else:
        for k, v in fields.items():
            setattr(row, k, v)
    return row


PREORDER_NOTE = "Только по предзаказу — свяжитесь с нами в любом мессенджере."
FREE_OPTION_NOTE = "{title} — бесплатно."
BASE_VARIANT_TITLE = "Стандарт"


def _description(product: dict) -> str | None:
    desc = (product.get("description") or "").strip()
    extra: list[str] = []
    if product.get("is_preorder"):
        extra.append(PREORDER_NOTE)
    for opt in product.get("options") or []:
        if not opt["price"]:
            extra.append(FREE_OPTION_NOTE.format(title=opt["title"]))
    if extra:
        desc = (desc + "\n\n" if desc else "") + "\n".join(extra)
    return desc or None


def _price_rows(product: dict) -> list[tuple[str, str | None, int, bool]]:
    """Плоский список (swv_key, variant_title, price, is_default) для товара."""
    base_price = int(product["price"])
    variants = product.get("variants") or []
    paid_options = [o for o in (product.get("options") or []) if o["price"]]

    rows: list[tuple[str, str | None, int, bool]] = []
    if variants:
        # Товар с выбором (цвет/аромат) — по SWV на значение, цена общая.
        for vi, variant in enumerate(variants):
            for value in variant["values"]:
                rows.append((f"var-{vi}-{value}", value, base_price, not rows))
        return rows

    rows.append(("base", None, base_price, True))
    for oi, opt in enumerate(paid_options):
        rows.append(
            (f"opt-{oi}", f"С опцией «{opt['title']}»", base_price + int(opt["price"]), False)
        )
    if len(rows) > 1 and rows[0][1] is None:
        # Рядом с опцией безымянный вариант выглядит дырой — даём базе имя.
        rows[0] = ("base", BASE_VARIANT_TITLE, base_price, True)
    return rows


async def seed(path: Path, assets_base_url: str) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    shop = data["shop"]
    base = assets_base_url.rstrip("/")

    async with AsyncSessionLocal() as db:
        store = await _upsert(
            db,
            Store,
            _sid("store", "main"),
            title=shop["name"],
            address=", ".join(shop.get("addresses") or []) or None,
            phone=shop.get("phone_raw"),
        )

        cat_ids: dict[str, str] = {}
        for pos, cat in enumerate(data["categories"]):
            row = await _upsert(
                db,
                Category,
                _sid("category", cat["key"]),
                title=cat["title"],
                slug=cat.get("slug"),
                group_id=RECIPES_GROUP_ID,
                position=pos,
                status="on",
                deleted=False,
            )
            cat_ids[cat["key"]] = row.id

        n_products = n_images = 0
        for product in data["products"]:
            pid = product["id"]
            prices = _price_rows(product)
            all_prices = [p for _, _, p, _ in prices]

            spec = await _upsert(
                db,
                Specification,
                _sid("spec", pid),
                title=product["title"],
                description=_description(product),
                # Предзаказные позиции таплинк помечает is_sellable=0, но на
                # витрине они продаются (с пометкой в описании) — держим "on".
                status="on",
                public=True,
                min_price=min(all_prices),
                max_price=max(all_prices),
                category_id=cat_ids.get(product.get("category_key")),
            )

            first_image_id = None
            for idx, img in enumerate(product.get("images") or []):
                image_id = _sid("image", pid, idx)
                await _upsert(
                    db,
                    Image,
                    image_id,
                    file=f"{base}/{img['local']}",
                    file_shop=f"{base}/{img['local']}",
                    file_medium=f"{base}/{img['local']}",
                    file_small=f"{base}/{img['local']}",
                )
                await _upsert(
                    db,
                    SpecificationImage,
                    _sid("spec-image", pid, idx),
                    specification_id=spec.id,
                    image_id=image_id,
                    position=idx,
                )
                if first_image_id is None:
                    first_image_id = image_id
                n_images += 1
            spec.logo_id = first_image_id

            for swv_key, variant_title, price, is_default in prices:
                variant_id = None
                if variant_title is not None:
                    variant_id = _sid("variant", pid, variant_title)
                    await _upsert(
                        db, SpecificationVariant, variant_id, title=variant_title
                    )
                swv_id = _sid("swv", pid, swv_key)
                await _upsert(
                    db,
                    SpecificationWithVariants,
                    swv_id,
                    specification_id=spec.id,
                    variant_id=variant_id,
                    is_default=is_default,
                    status="on",
                )
                await _upsert(
                    db,
                    SpecificationVariantPrice,
                    _sid("price", pid, swv_key),
                    spec_with_variants_id=swv_id,
                    price_value=price,
                    status="on",
                    store_id=None,
                )
            n_products += 1

        await db.commit()
        print(
            f"Seeded store '{store.title}': {len(cat_ids)} categories, "
            f"{n_products} products, {n_images} images."
        )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed client catalog from JSON.")
    parser.add_argument("file", type=Path, help="Path to catalog.json")
    parser.add_argument(
        "--assets-base-url",
        default="http://localhost:3000/products",
        help="Base URL where product images are hosted (frontend /public/products)",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    asyncio.run(seed(args.file, args.assets_base_url))


if __name__ == "__main__":
    main()
