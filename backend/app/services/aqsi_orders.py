"""Отложенные заказы aQsi (v2 Orders) — оплата картой через сам терминал.

Правильный флоу карточной оплаты на смарт-терминале aQsi: бэк создаёт
отложенный заказ, привязанный к кассе (POST /pub/v2/Orders/simple), кассир
открывает его на терминале и жмёт оплату — касса проводит эквайринг и сама
фискализирует чек. Планшет поллит статус заказа и записывает продажу в CRM
только после статуса «Оплачен» — до этого денег нет и продажи нет.

Суммы в v2 Orders — в рублях (float), в отличие от v4 Receipts, где копейки.
"""

import logging
from datetime import datetime, timezone
from decimal import Decimal

import httpx

from app.config import settings
from app.services.aqsi import REQUEST_TIMEOUT_SECONDS, _device_id, _headers
from app.services.http_ssl import verify_option

logger = logging.getLogger(__name__)

# Признак способа расчёта (1214): 4 = полный расчёт; предмет (1212): 1 = товар.
PAYMENT_METHOD_FULL = 4
PAYMENT_SUBJECT_GOODS = 1

# Статусы заказа, которые возвращает GET /v2/Orders/simple/{id}.
STATUS_PAID = "Оплачен"
STATUS_CANCELLED = "Отменен"


def build_order_body(
    *,
    order_id: str,
    number: str,
    items: list[dict],
    creds=None,
) -> dict:
    """Тело PostOrderV2. `items`: [{title, unit_price (руб), quantity}].

    Заказ оставлен редактируемым НАМЕРЕННО: с isEditableByDevice=False касса
    на боевой точке открывала заказ только на просмотр — кассир не мог ни
    оплатить, ни отменить его («ни туда ни сюда», 2026-08-07). Подмена суммы
    кассиром не страшна: перед записью продажи сервер сверяет сумму заказа
    с серверной и при расхождении продажу не записывает (409 на планшете).
    """
    positions = [
        {
            "text": str(item["title"])[:128],
            "price": float(item["unit_price"]),
            "quantity": float(item["quantity"]),
            "tax": settings.aqsi_vat_rate_id,
            "paymentMethodType": PAYMENT_METHOD_FULL,
            "paymentSubjectType": PAYMENT_SUBJECT_GOODS,
        }
        for item in items
    ]
    return {
        "id": order_id,
        "number": number,
        "dateTime": datetime.now(timezone.utc).isoformat(),
        "device": str(_device_id(creds)),
        "content": {"type": 1, "positions": positions},  # 1 = приход
    }


async def create_order(body: dict, creds=None) -> None:
    """Создать отложенный заказ на кассе. Исключения — наверх: вызывающий
    код переводит их в понятную кассиру ошибку, продажа ещё не существует."""
    async with httpx.AsyncClient(
        timeout=REQUEST_TIMEOUT_SECONDS, verify=verify_option()
    ) as client:
        resp = await client.post(
            f"{settings.aqsi_api_url}/v2/Orders/simple",
            json=body,
            headers=_headers(creds),
        )
    # Живая касса отвечает 201 Created (спека обещает 200) с guid заказа.
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"aQsi {resp.status_code}: {resp.text[:300]}")


async def get_order(order_id: str, creds=None) -> dict:
    """Текущее состояние заказа (GET /v2/Orders/simple/{id})."""
    async with httpx.AsyncClient(
        timeout=REQUEST_TIMEOUT_SECONDS, verify=verify_option()
    ) as client:
        resp = await client.get(
            f"{settings.aqsi_api_url}/v2/Orders/simple/{order_id}",
            headers=_headers(creds),
        )
    if resp.status_code != 200:
        raise RuntimeError(f"aQsi {resp.status_code}: {resp.text[:300]}")
    return resp.json() or {}


def order_state(payload: dict) -> str:
    """Свести русский статус aQsi к машинному: paid | cancelled | pending.

    «Част. оплачен» остаётся pending — продажу записываем только по полной
    оплате; частичную кассир завершает на терминале.
    """
    status = (payload.get("status") or "").strip()
    if status == STATUS_PAID:
        return "paid"
    if status == STATUS_CANCELLED:
        return "cancelled"
    return "pending"


async def cancel_order(order_id: str, creds=None) -> None:
    """Снять заказ с кассы (кассир передумал / покупатель ушёл).

    404 не ошибка: заказ мог быть уже отменён с самой кассы.
    """
    async with httpx.AsyncClient(
        timeout=REQUEST_TIMEOUT_SECONDS, verify=verify_option()
    ) as client:
        resp = await client.delete(
            f"{settings.aqsi_api_url}/v2/Orders/simple/{order_id}",
            headers=_headers(creds),
        )
    if resp.status_code not in (200, 204, 404):
        raise RuntimeError(f"aQsi {resp.status_code}: {resp.text[:300]}")
