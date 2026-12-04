"""Registra no servidor o aceite dos termos: versão e data (decisão 0022).

Revision ID: 0003
Revises: 0002
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE contas ADD COLUMN IF NOT EXISTS termos_versao text, "
               "ADD COLUMN IF NOT EXISTS termos_aceitos_em timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE contas DROP COLUMN IF EXISTS termos_versao, DROP COLUMN IF EXISTS termos_aceitos_em")
