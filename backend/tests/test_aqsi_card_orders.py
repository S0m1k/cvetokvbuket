"""Оплата картой через кассу aQsi (отложенные заказы v2, /v1/pos/aqsi-orders).

Флоу: планшет отправляет корзину отложенным заказом на кассу → кассир
принимает карту на терминале (касса сама фискализирует) → планшет поллит
статус → после «Оплачен» записывает продажу с fiscalizedByDevice. Сервер
не верит планшету: перед записью сам сверяет у aQsi статус и сумму заказа.
"""

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.catalog_models import Bouquet, Store
from app.config import settings
from app.inventory_models import Item
from app.services import aqsi_orders
from tests.conftest import TestingSessionLocal


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def seed(client):
    async with TestingSessionLocal() as db:
        store = Store(title="Точка")
        db.add(store)
        await db.flush()
        db.add(Bouquet(title="Букет", status="window", amount=5000, sale_amount=5400, store_id=store.id))
        rose = Item(title="Роза", min_price=200, max_price=350)
        db.add(rose)
        await db.commit()
        bouquet_id = (
            await db.execute(select(Bouquet.id).where(Bouquet.title == "Букет"))
        ).scalar_one()
        return {"store_id": store.id, "bouquet_id": bouquet_id, "item_id": rose.id}


@pytest.fixture
def aqsi_enabled(monkeypatch):
    monkeypatch.setattr(settings, "aqsi_api_key", "test-key")
    monkeypatch.setattr(settings, "aqsi_device_id", 42)


async def _open_shift(client, token, seed):
    resp = await client.post(
        "/api/v1/pos/shifts",
        json={"storeId": seed["store_id"], "countedCash": 0},
        headers=_auth(token),
    )
    assert resp.status_code in (201, 409), resp.text


async def test_create_order_prices_server_side(
    client, worker_token, seed, aqsi_enabled, monkeypatch
):
    captured = {}

    async def fake_create(body, creds=None):
        captured.update(body)

    monkeypatch.setattr(aqsi_orders, "create_order", fake_create)
    await _open_shift(client, worker_token, seed)

    resp = await client.post(
        "/api/v1/pos/aqsi-orders",
        json={
            "storeId": seed["store_id"],
            "items": [
                {"bouquetId": seed["bouquet_id"]},
                {"inventoryItemId": seed["item_id"], "quantity": 2},
            ],
        },
        headers=_auth(worker_token),
    )
    assert resp.status_code == 201, resp.text
    attrs = resp.json()["data"]["attributes"]
    # 5400 (букет по серверной цене) + 2 × 350 (розница товара) = 6100.
    assert attrs["total"] == 6100.0
    assert attrs["state"] == "pending"

    positions = captured["content"]["positions"]
    assert {p["text"] for p in positions} == {"Букет - Букет", "Роза"}
    # Заказ намеренно редактируемый: isEditableByDevice=False блокировал на
    # кассе и оплату (боевое наблюдение 2026-08-07). Защита сумм — серверная
    # сверка перед записью продажи, а не запрет редактирования.
    assert "isEditableByDevice" not in captured
    assert all("editable" not in p for p in positions)
    assert captured["device"] == "42"


async def test_create_order_requires_aqsi_and_shift(client, worker_token, seed, aqsi_enabled):
    # Без открытой смены — 409, до кассы ничего не уходит.
    resp = await client.post(
        "/api/v1/pos/aqsi-orders",
        json={"storeId": seed["store_id"], "items": [{"bouquetId": seed["bouquet_id"]}]},
        headers=_auth(worker_token),
    )
    assert resp.status_code == 409


async def test_create_order_without_aqsi_keys(client, worker_token, seed):
    await _open_shift(client, worker_token, seed)
    resp = await client.post(
        "/api/v1/pos/aqsi-orders",
        json={"storeId": seed["store_id"], "items": [{"bouquetId": seed["bouquet_id"]}]},
        headers=_auth(worker_token),
    )
    assert resp.status_code == 409
    assert "aQsi" in resp.json()["detail"]


async def test_sale_fiscalized_by_device_verifies_with_aqsi(
    client, worker_token, seed, aqsi_enabled, monkeypatch
):
    """Продажа с fiscalizedByDevice: сервер сверяет статус и сумму у aQsi,
    чек не пробивает повторно (provider=aqsi-device, статус registered)."""
    paid_payload = {
        "status": "Оплачен",
        "content": {"positions": [{"price": 5400.0, "quantity": 1.0}]},
    }

    async def fake_get(order_id, creds=None):
        return paid_payload

    called = {"receipt": 0}

    async def fail_process(body, creds=None):
        called["receipt"] += 1
        raise AssertionError("свой чек не должен пробиваться")

    from app.services import aqsi

    monkeypatch.setattr(aqsi_orders, "get_order", fake_get)
    monkeypatch.setattr(aqsi, "process_receipt", fail_process)
    await _open_shift(client, worker_token, seed)

    resp = await client.post(
        "/api/v1/pos/sales",
        json={
            "storeId": seed["store_id"],
            "items": [{"bouquetId": seed["bouquet_id"]}],
            "payment": {
                "method": "card",
                "fiscalizedByDevice": True,
                "aqsiOrderId": "11111111-1111-1111-1111-111111111111",
            },
        },
        headers=_auth(worker_token),
    )
    assert resp.status_code == 201, resp.text
    fiscal = resp.json()["meta"]["fiscal"]
    assert fiscal["status"] == "registered"
    assert called["receipt"] == 0

    # Заказ не оплачен → продажа не записывается.
    paid_payload["status"] = "Отложен"
    resp = await client.post(
        "/api/v1/pos/sales",
        json={
            "storeId": seed["store_id"],
            "items": [{"inventoryItemId": seed["item_id"], "quantity": 1}],
            "payment": {
                "method": "card",
                "fiscalizedByDevice": True,
                "aqsiOrderId": "11111111-1111-1111-1111-111111111111",
            },
        },
        headers=_auth(worker_token),
    )
    assert resp.status_code == 409
    assert "не оплачен" in resp.json()["detail"]

    # Сумма на кассе не совпадает с серверной → тоже 409.
    paid_payload["status"] = "Оплачен"
    paid_payload["content"]["positions"] = [{"price": 1.0, "quantity": 1.0}]
    resp = await client.post(
        "/api/v1/pos/sales",
        json={
            "storeId": seed["store_id"],
            "items": [{"inventoryItemId": seed["item_id"], "quantity": 1}],
            "payment": {
                "method": "card",
                "fiscalizedByDevice": True,
                "aqsiOrderId": "11111111-1111-1111-1111-111111111111",
            },
        },
        headers=_auth(worker_token),
    )
    assert resp.status_code == 409
    assert "не совпадает" in resp.json()["detail"]


async def test_fiscalized_by_device_requires_card_and_order_id(
    client, worker_token, seed, aqsi_enabled
):
    await _open_shift(client, worker_token, seed)
    resp = await client.post(
        "/api/v1/pos/sales",
        json={
            "storeId": seed["store_id"],
            "items": [{"bouquetId": seed["bouquet_id"]}],
            "payment": {"method": "cash", "fiscalizedByDevice": True},
        },
        headers=_auth(worker_token),
    )
    assert resp.status_code == 400

    resp = await client.post(
        "/api/v1/pos/sales",
        json={
            "storeId": seed["store_id"],
            "items": [{"bouquetId": seed["bouquet_id"]}],
            "payment": {"method": "card", "fiscalizedByDevice": True},
        },
        headers=_auth(worker_token),
    )
    assert resp.status_code == 400


def test_order_state_mapping():
    assert aqsi_orders.order_state({"status": "Оплачен"}) == "paid"
    assert aqsi_orders.order_state({"status": "Отменен"}) == "cancelled"
    assert aqsi_orders.order_state({"status": "Отложен"}) == "pending"
    assert aqsi_orders.order_state({"status": "Част. оплачен"}) == "pending"
    assert aqsi_orders.order_state({}) == "pending"
