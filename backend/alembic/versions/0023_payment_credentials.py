"""Платёжные реквизиты ТБанк/aQsi в shop_settings (админ «Оплата и касса»)

Revision ID: 0023_payment_credentials
Revises: 0022_payment_shift
Create Date: 2026-08-05

Реквизиты эквайринга и кассы задаются владельцем из админки и хранятся в
singleton-строке shop_settings. NULL = используется значение из .env —
env остаётся фолбэком, чтобы инсталляция работала до первой настройки из UI.
"""

from alembic import op
import sqlalchemy as sa

revision = "0023_payment_credentials"
down_revision = "0022_payment_shift"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("shop_settings") as batch:
        batch.add_column(sa.Column("tbank_terminal_key", sa.String(), nullable=True))
        batch.add_column(sa.Column("tbank_secret_key", sa.String(), nullable=True))
        batch.add_column(sa.Column("aqsi_api_key", sa.String(), nullable=True))
        batch.add_column(sa.Column("aqsi_device_id", sa.String(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("shop_settings") as batch:
        batch.drop_column("aqsi_device_id")
        batch.drop_column("aqsi_api_key")
        batch.drop_column("tbank_secret_key")
        batch.drop_column("tbank_terminal_key")
