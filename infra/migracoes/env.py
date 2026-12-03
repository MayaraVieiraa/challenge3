import os
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine


def _carregar_env() -> None:
    if "DATABASE_URL" in os.environ:
        return
    arq = Path(__file__).resolve().parents[2] / ".env"
    if not arq.is_file():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(arq, override=False)
        return
    except ImportError:
        pass
    for linha in arq.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip().strip("'\""))


_carregar_env()
url = os.environ["DATABASE_URL"]


def run_migrations_online() -> None:
    with create_engine(url).connect() as conn:
        context.configure(connection=conn, target_metadata=None)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    context.configure(url=url, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    run_migrations_online()
