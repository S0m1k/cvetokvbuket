"""Реквизиты ТБанк/aQsi из админки («Оплата и касса», /admin/shop-settings).

Секреты никогда не отдаются наружу (только флаг «задан»); пустая строка в
PUT очищает значение (фолбэк на .env); services/credentials.py резолвит
эффективные реквизиты: строка shop_settings приоритетнее env.
"""

import pytest

from tests.conftest import TestingSessionLocal


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _payload(attrs: dict) -> dict:
    return {"data": {"type": "shop-settings", "attributes": attrs}}


@pytest.mark.asyncio
async def test_put_and_mask_payment_credentials(client, worker_token):
    resp = await client.put(
        "/api/v1/shop-settings",
        json=_payload(
            {
                "tbankTerminalKey": "1700000000000DEMO",
                "tbankSecretKey": "supersecret",
                "aqsiApiKey": "aqsi-key-123",
                "aqsiDeviceId": "42",
            }
        ),
        headers=_auth(worker_token),
    )
    assert resp.status_code == 200, resp.text
    attrs = resp.json()["data"]["attributes"]

    # Несекретные поля видны, секреты — только флагом.
    assert attrs["tbankTerminalKey"] == "1700000000000DEMO"
    assert attrs["aqsiDeviceId"] == "42"
    assert attrs["tbankSecretKeySet"] is True
    assert attrs["aqsiApiKeySet"] is True
    assert "tbankSecretKey" not in attrs
    assert "aqsiApiKey" not in attrs

    # PUT без ключей-секретов не трогает сохранённые значения.
    resp = await client.put(
        "/api/v1/shop-settings",
        json=_payload({"shopTitle": "Цветок в букет"}),
        headers=_auth(worker_token),
    )
    attrs = resp.json()["data"]["attributes"]
    assert attrs["tbankSecretKeySet"] is True
    assert attrs["aqsiApiKeySet"] is True

    # Пустая строка очищает секрет (возврат к .env).
    resp = await client.put(
        "/api/v1/shop-settings",
        json=_payload({"tbankSecretKey": "", "aqsiApiKey": ""}),
        headers=_auth(worker_token),
    )
    attrs = resp.json()["data"]["attributes"]
    assert attrs["tbankSecretKeySet"] is False
    assert attrs["aqsiApiKeySet"] is False


@pytest.mark.asyncio
async def test_non_ascii_credential_rejected_on_save(client, worker_token):
    """Ключ с невидимым символом из буфера обмена должен отсекаться сразу,
    а не падать кодеком при первой же продаже."""
    resp = await client.put(
        "/api/v1/shop-settings",
        json=_payload({"aqsiApiKey": "IvpM×abc"}),
        headers=_auth(worker_token),
    )
    assert resp.status_code == 400
    assert "×" in resp.json()["detail"]

    # Кириллическая «с» вместо латинской — визуально неотличима.
    resp = await client.put(
        "/api/v1/shop-settings",
        json=_payload({"tbankTerminalKey": "1700000000сDEMO"}),
        headers=_auth(worker_token),
    )
    assert resp.status_code == 400

    # Нормальный ASCII-ключ сохраняется.
    resp = await client.put(
        "/api/v1/shop-settings",
        json=_payload({"aqsiApiKey": "IvpMabc123"}),
        headers=_auth(worker_token),
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["attributes"]["aqsiApiKeySet"] is True


@pytest.mark.asyncio
async def test_aqsi_device_id_must_be_number(client, worker_token):
    resp = await client.put(
        "/api/v1/shop-settings",
        json=_payload({"aqsiDeviceId": "abc"}),
        headers=_auth(worker_token),
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_effective_credentials_db_over_env(client, worker_token):
    from app.services.credentials import get_payment_credentials

    # До настройки из UI действует .env (conftest: TBANK_* = "unused").
    async with TestingSessionLocal() as db:
        creds = await get_payment_credentials(db)
    assert creds.tbank_terminal_key == "unused"
    assert creds.tbank_secret_key == "unused"
    assert creds.aqsi_enabled is False

    await client.put(
        "/api/v1/shop-settings",
        json=_payload(
            {
                "tbankTerminalKey": "ui-terminal",
                "tbankSecretKey": "ui-secret",
                "aqsiApiKey": "ui-aqsi",
                "aqsiDeviceId": "7",
            }
        ),
        headers=_auth(worker_token),
    )

    async with TestingSessionLocal() as db:
        creds = await get_payment_credentials(db)
    assert creds.tbank_terminal_key == "ui-terminal"
    assert creds.tbank_secret_key == "ui-secret"
    assert creds.aqsi_api_key == "ui-aqsi"
    assert creds.aqsi_device_id == 7
    assert creds.aqsi_enabled is True


@pytest.mark.asyncio
async def test_webhook_verifies_with_ui_secret(client, worker_token):
    """Вебхук ТБанка проверяет подпись секретом из админки, не из .env."""
    import hashlib

    await client.put(
        "/api/v1/shop-settings",
        json=_payload({"tbankSecretKey": "ui-webhook-secret"}),
        headers=_auth(worker_token),
    )

    params = {
        "TerminalKey": "t",
        "OrderId": "no-such-order",
        "Status": "CONFIRMED",
        "PaymentId": "1",
        "Amount": "100",
    }
    src = dict(params)
    src["Password"] = "ui-webhook-secret"
    token = hashlib.sha256(
        "".join(str(src[k]) for k in sorted(src)).encode()
    ).hexdigest()

    # Подпись env-секретом ("unused") больше не проходит.
    bad = dict(params)
    bad["Token"] = "0" * 64
    resp = await client.post("/api/payments/webhook", json=bad)
    assert resp.status_code == 400

    good = dict(params)
    good["Token"] = token
    resp = await client.post("/api/payments/webhook", json=good)
    # Неизвестный заказ — но подпись валидна, вебхук отвечает OK.
    assert resp.status_code == 200
