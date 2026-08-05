"""Эффективные платёжные реквизиты: строка shop_settings → фолбэк .env.

Владелец задаёт ключи ТБанк/aQsi из админки («Онлайн-витрина» → «Оплата и
касса»); пустое значение в БД означает «взять из .env». Читается на каждый
платёжный запрос — объём таких запросов мал, зато смена ключей в UI действует
сразу во всех воркерах без рестарта.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.dictionary_models import ShopSettings


@dataclass(frozen=True)
class PaymentCredentials:
    tbank_terminal_key: str
    tbank_secret_key: str
    aqsi_api_key: str | None
    aqsi_device_id: int | None

    @property
    def aqsi_enabled(self) -> bool:
        return bool(self.aqsi_api_key and self.aqsi_device_id)


def _int_or_none(raw) -> int | None:
    try:
        return int(str(raw).strip()) if raw not in (None, "") else None
    except (TypeError, ValueError):
        return None


async def get_payment_credentials(db: AsyncSession) -> PaymentCredentials:
    row = (
        await db.execute(
            select(ShopSettings).where(ShopSettings.id == ShopSettings.SINGLETON_ID)
        )
    ).scalar_one_or_none()

    return PaymentCredentials(
        tbank_terminal_key=(row.tbank_terminal_key if row else None)
        or settings.tbank_terminal_key,
        tbank_secret_key=(row.tbank_secret_key if row else None)
        or settings.tbank_secret_key,
        aqsi_api_key=(row.aqsi_api_key if row else None) or settings.aqsi_api_key,
        aqsi_device_id=_int_or_none(row.aqsi_device_id if row else None)
        or settings.aqsi_device_id,
    )
