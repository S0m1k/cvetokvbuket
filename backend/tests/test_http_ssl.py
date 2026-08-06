"""Выбор доверенных CA для исходящих запросов (CA_BUNDLE).

Т-Банк перешёл на сертификаты Минцифры; httpx игнорирует системное
хранилище, поэтому путь к бандлу передаётся ему явно.
"""

import ssl

import pytest

from app.config import settings
from app.services import http_ssl


def test_verify_option_defaults_to_httpx_behaviour(monkeypatch):
    monkeypatch.setattr(settings, "ca_bundle", None)
    assert http_ssl.verify_option() is True


def test_verify_option_builds_context_from_bundle(monkeypatch, tmp_path):
    # Настоящий CA-файл: контекст обязан построиться без ошибок.
    import certifi

    bundle = tmp_path / "ca-bundle.pem"
    bundle.write_text(certifi.contents(), encoding="ascii")

    monkeypatch.setattr(settings, "ca_bundle", str(bundle))
    http_ssl._context.cache_clear()

    ctx = http_ssl.verify_option()
    assert isinstance(ctx, ssl.SSLContext)
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.get_ca_certs(), "в контекст не загрузился ни один сертификат"

    http_ssl._context.cache_clear()


def test_missing_bundle_fails_loudly(monkeypatch, tmp_path):
    """Опечатка в пути не должна тихо откатываться на проверку по умолчанию:
    иначе платежи снова упадут на TLS, но уже без понятной причины."""
    monkeypatch.setattr(settings, "ca_bundle", str(tmp_path / "нет-такого.pem"))
    http_ssl._context.cache_clear()

    with pytest.raises(FileNotFoundError):
        http_ssl.verify_option()

    http_ssl._context.cache_clear()
