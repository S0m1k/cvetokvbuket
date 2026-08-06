"""Доверенные корневые сертификаты для исходящих HTTPS-запросов.

T-API Т-Банка перешёл на сертификаты Минцифры (Russian Trusted Root/Sub CA).
Их нет ни в системном хранилище по умолчанию, ни в бандле certifi, который
httpx использует сам по себе, — поэтому переменные окружения вроде
SSL_CERT_FILE на httpx не действуют и путь к бандлу приходится передавать
явно.

`CA_BUNDLE` указывает на файл, где публичные CA уже объединены с
сертификатами Минцифры (см. docs/clients — /etc/ssl/russian-trusted/). Пусто
= поведение httpx по умолчанию, так что dev и тесты работают без настройки.
"""

import ssl
from functools import lru_cache

from app.config import settings


@lru_cache(maxsize=1)
def _context(cafile: str) -> ssl.SSLContext:
    """Контекст кэшируется: разбор сотни сертификатов на каждый запрос лишний."""
    return ssl.create_default_context(cafile=cafile)


def verify_option() -> ssl.SSLContext | bool:
    """Значение для параметра httpx `verify=`."""
    if not settings.ca_bundle:
        return True
    return _context(settings.ca_bundle)
