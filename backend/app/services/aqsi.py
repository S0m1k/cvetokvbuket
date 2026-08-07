"""Клиент облака aQsi — фискализация чеков продаж POS (54-ФЗ).

Чек создаётся асинхронной операцией устройства: POST {aqsi_api_url}/v4/Receipts/process
с заголовком `x-client-key: Application <API-ключ>` возвращает operationId, сама
фискализация происходит на смарт-терминале aQsi. Статус — GET /v4/Operations/{id}.

Значения-константы — стандартные теги ФФД:
- признак расчёта (1054): 1 = приход;
- признак способа расчёта (1214): 4 = полный расчёт;
- предмет расчёта (1212): 1 = товар;
- код единицы (2108, ФФД 1.2): 0 = штуки;
- тип оплаты aQsi: 0 = наличные, 1 = безналичные.
СНО (1055) и ставка НДС берутся из настроек (aqsi_tax_system_code / aqsi_vat_rate_id).
"""

import logging
from decimal import Decimal

import httpx

from app.config import settings
from app.services.http_ssl import verify_option

logger = logging.getLogger(__name__)

DOC_TYPE_INCOME = 1  # приход
CALCULATION_TYPE_FULL = 4  # полный расчёт
CALCULATION_TYPE_ADVANCE = 3  # аванс (предоплата заказа без известного состава)
CALCULATION_SUBJECT_GOODS = 1  # товар
CALCULATION_SUBJECT_PAYMENT = 10  # платёж (для аванса)
UNIT_PIECE = 0  # штуки
PAYMENT_TYPE_BY_METHOD = {"cash": 0, "card": 1}

REQUEST_TIMEOUT_SECONDS = 15


def is_enabled(creds=None) -> bool:
    """Фискализация активна, только когда задан ключ и id кассы.

    `creds` — PaymentCredentials из services/credentials.py (реквизиты из
    админки, фолбэк .env); None = только .env (старое поведение)."""
    if creds is not None:
        return creds.aqsi_enabled
    return bool(settings.aqsi_api_key and settings.aqsi_device_id)


def _api_key(creds=None) -> str | None:
    return (creds.aqsi_api_key if creds is not None else None) or settings.aqsi_api_key


def _device_id(creds=None) -> int | None:
    return (creds.aqsi_device_id if creds is not None else None) or settings.aqsi_device_id


def _headers(creds=None) -> dict:
    return {"x-client-key": f"Application {_api_key(creds)}"}


def _kopecks(amount: Decimal | float | int) -> int:
    return int(round(float(amount) * 100))


def _qty_str(quantity) -> str:
    """Количество как строка с точкой, без хвостовых нулей ('3.000' → '3')."""
    return format(Decimal(str(quantity)).normalize(), "f")


# СНО (тег 1055) — битовая маска ФФД. Касса регистрируется в ФНС на
# конкретный режим, и чек с чужим значением она отвергает надписью на бумаге
# «Указана недопустимая СНО».
TAX_SYSTEM_TITLES = {
    1: "ОСН",
    2: "УСН доход",
    4: "УСН доход-расход",
    8: "ЕНВД",
    16: "ЕСХН",
    32: "ПСН (патент)",
}


async def fetch_device_tax_system(creds=None) -> int | None:
    """Режим налогообложения, на который зарегистрирована касса.

    Источник истины — сама касса (`deviceSetting.receiptTaxSystem`), а не
    наш конфиг: угадывать СНО руками означает ловить отказ уже на бумажном
    чеке у покупателя. Возвращает None, если aQsi недоступна.
    """
    try:
        async with httpx.AsyncClient(
            timeout=REQUEST_TIMEOUT_SECONDS, verify=verify_option()
        ) as client:
            devices = await client.get(
                f"{settings.aqsi_api_url}/v4/Devices", headers=_headers(creds)
            )
            device_id = _device_id(creds)
            row = next(
                (
                    d
                    for d in (devices.json() or {}).get("rows", [])
                    if str(d.get("id")) == str(device_id)
                ),
                None,
            )
            setting_id = ((row or {}).get("deviceSetting") or {}).get("id")
            if not setting_id:
                return None
            resp = await client.get(
                f"{settings.aqsi_api_url}/v4/DeviceSettings/{setting_id}",
                headers=_headers(creds),
            )
        return (resp.json() or {}).get("receiptTaxSystem")
    except Exception as exc:  # диагностика не должна ронять продажу
        logger.warning("aQsi: не удалось прочитать СНО кассы: %s", exc)
        return None


def build_receipt_body(
    *,
    items: list[dict],
    method: str,
    total: Decimal,
    customer_email: str | None = None,
    cashier_name: str | None = None,
    calculation_type_id: int = CALCULATION_TYPE_FULL,
    calculation_subject_id: int = CALCULATION_SUBJECT_GOODS,
    creds=None,
) -> dict:
    """Тело ReceiptReqV3. `items`: [{title, unit_price, quantity}].

    Продажа — полный расчёт/товар (по умолчанию); предоплата заказа —
    calculation_type_id=CALCULATION_TYPE_ADVANCE + subject PAYMENT.
    """
    positions = [
        {
            "info": {
                "name": str(item["title"])[:128],
                "finalPrice": _kopecks(item["unit_price"]),
                "baseQuantity": _qty_str(item["quantity"]),
                "calculationTypeId": calculation_type_id,
                "calculationSubjectId": calculation_subject_id,
                "taxRateId": settings.aqsi_vat_rate_id,
                "quantityUnitId": UNIT_PIECE,
            }
        }
        for item in items
    ]
    info: dict = {"taxSystemCode": settings.aqsi_tax_system_code}
    if customer_email:
        info["customerInfo"] = {"email": customer_email}
    if cashier_name:
        info["cashierInfo"] = {"name": cashier_name}

    return {
        "deviceId": _device_id(creds),
        "typeId": DOC_TYPE_INCOME,
        "info": info,
        "positions": positions,
        "payments": [
            {"type": PAYMENT_TYPE_BY_METHOD[method], "amount": _kopecks(total)}
        ],
        "ignoreItemCodeCheck": True,
        "skipPrinting": False,
    }


async def process_receipt(body: dict, creds=None) -> str:
    """Создать операцию чека, вернуть operationId. Исключения — наверх:
    вызывающий код переводит чек в failed, продажа не блокируется."""
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS, verify=verify_option()) as client:
        resp = await client.post(
            f"{settings.aqsi_api_url}/v4/Receipts/process",
            json=body,
            headers=_headers(creds),
        )
    if resp.status_code != 200:
        raise RuntimeError(f"aQsi {resp.status_code}: {resp.text[:300]}")
    operation_id = (resp.json() or {}).get("operationId")
    if not operation_id:
        raise RuntimeError(f"aQsi: нет operationId в ответе: {resp.text[:300]}")
    return str(operation_id)


async def get_operation(operation_id: str, creds=None) -> dict:
    """Статус асинхронной операции устройства (GET /v4/Operations/{id})."""
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS, verify=verify_option()) as client:
        resp = await client.get(
            f"{settings.aqsi_api_url}/v4/Operations/{operation_id}",
            headers=_headers(creds),
        )
    if resp.status_code != 200:
        raise RuntimeError(f"aQsi {resp.status_code}: {resp.text[:300]}")
    return resp.json() or {}
