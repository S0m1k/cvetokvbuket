"""Проверка связки с кассой aQsi перед первой продажей.

Usage:
    python -m app.scripts.aqsi_check

Отвечает на три вопроса, каждый из которых стоил нам отдельного разбора на
боевой точке:
  1. принимается ли API-ключ (иначе aQsi отвечает 401 Unauthorized);
  2. тот ли ID кассы задан — API ждёт внутренний id устройства, а не номер
     с бумажного чека (чужой id тоже даёт 401, что уводит расследование не
     туда);
  3. совпадает ли наша СНО с той, на которую касса зарегистрирована в ФНС —
     иначе продажа пройдёт, а касса напечатает «Указана недопустимая СНО».

Читает те же реквизиты, что и продажа: настройки из админки, фолбэк .env.
"""

import asyncio

import httpx

from app.config import settings
from app.database import AsyncSessionLocal
from app.services import aqsi
from app.services.credentials import get_payment_credentials
from app.services.http_ssl import verify_option


async def check() -> bool:
    async with AsyncSessionLocal() as db:
        creds = await get_payment_credentials(db)

    if not creds.aqsi_api_key:
        print("✗ API-ключ aQsi не задан (админка → «Оплата и касса» или AQSI_API_KEY)")
        return False

    headers = {"x-client-key": f"Application {creds.aqsi_api_key}"}
    async with httpx.AsyncClient(timeout=20, verify=verify_option()) as client:
        resp = await client.get(
            f"{settings.aqsi_api_url}/v4/Devices", headers=headers
        )

    if resp.status_code == 401:
        print("✗ aQsi отвергает ключ (401). Перевыпустите его в ЛК aQsi.")
        return False
    if resp.status_code != 200:
        print(f"✗ aQsi ответила {resp.status_code}: {resp.text[:200]}")
        return False

    rows = (resp.json() or {}).get("rows", [])
    print(f"✓ ключ принят, касс в кабинете: {len(rows)}")
    for d in rows:
        print(
            f"    id={d.get('id')}  зав.№={d.get('serialNumber')}  ФН={d.get('fsNumber')}"
        )

    device_id = creds.aqsi_device_id
    if not device_id:
        print("✗ ID кассы не задан")
        return False
    if not any(str(d.get("id")) == str(device_id) for d in rows):
        print(
            f"✗ ID кассы {device_id} не найден среди касс кабинета — возьмите id из"
            " списка выше, а не номер с бумажного чека"
        )
        return False
    print(f"✓ ID кассы {device_id} найден")

    device_sno = await aqsi.fetch_device_tax_system(creds)
    ours = settings.aqsi_tax_system_code
    ours_title = aqsi.TAX_SYSTEM_TITLES.get(ours, "неизвестный код")
    if device_sno is None:
        print(f"? СНО кассы прочитать не удалось; отправляем {ours} ({ours_title})")
        return True
    device_title = aqsi.TAX_SYSTEM_TITLES.get(device_sno, "неизвестный код")
    if device_sno != ours:
        print(
            f"✗ СНО не совпадает: касса зарегистрирована на {device_sno}"
            f" ({device_title}), а мы отправляем {ours} ({ours_title})."
            f" Поставьте AQSI_TAX_SYSTEM_CODE={device_sno} в backend/.env"
        )
        return False
    print(f"✓ СНО совпадает: {device_sno} ({device_title})")
    return True


def main() -> None:
    ok = asyncio.run(check())
    print("\nИтог:", "всё готово к фискализации" if ok else "есть что починить")


if __name__ == "__main__":
    main()
