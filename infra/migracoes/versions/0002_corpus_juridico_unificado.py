"""Unifica metadados de corpus_juridico para o índice jurídico único (Decisão 0001).

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE corpus_juridico
        ADD COLUMN IF NOT EXISTS unidade_id text,
        ADD COLUMN IF NOT EXISTS texto_entrega text,
        ADD COLUMN IF NOT EXISTS metadata jsonb NOT NULL DEFAULT '{}'::jsonb;

    UPDATE corpus_juridico SET unidade_id = id WHERE unidade_id IS NULL;

    ALTER TABLE corpus_juridico
        DROP CONSTRAINT IF EXISTS corpus_juridico_tipo_fonte_check;
    ALTER TABLE corpus_juridico
        ADD CONSTRAINT corpus_juridico_tipo_fonte_check
        CHECK (tipo_fonte IN ('lei', 'sumula', 'oj', 'tema_repetitivo', 'ementa'));

    CREATE INDEX IF NOT EXISTS corpus_juridico_vigencia
        ON corpus_juridico (estado, tipo_fonte, vigencia_fim);
    CREATE INDEX IF NOT EXISTS corpus_juridico_unidade
        ON corpus_juridico (versao, unidade_id);
    """)


def downgrade() -> None:
    op.execute("""
    DROP INDEX IF EXISTS corpus_juridico_unidade;
    DROP INDEX IF EXISTS corpus_juridico_vigencia;
    ALTER TABLE corpus_juridico
        DROP CONSTRAINT IF EXISTS corpus_juridico_tipo_fonte_check;
    ALTER TABLE corpus_juridico
        ADD CONSTRAINT corpus_juridico_tipo_fonte_check
        CHECK (tipo_fonte IN ('lei', 'sumula', 'oj', 'ementa'));
    ALTER TABLE corpus_juridico
        DROP COLUMN IF EXISTS metadata,
        DROP COLUMN IF EXISTS texto_entrega,
        DROP COLUMN IF EXISTS unidade_id;
    """)
