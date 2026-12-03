"""Executa o worker: `uv run --group worker python -m worker.main`.

Só o worker carrega modelos. Ao iniciar, carrega do MLflow as versões marcadas "em uso" (worker/modelos).
"""
import os
import sys
from pathlib import Path

from redis import Redis
from rq import Queue, SimpleWorker, Worker

from .filas import ORDEM_PRIORIDADE


def _carregar_env() -> None:
    if "DATABASE_URL" in os.environ:
        return
    arq = Path(__file__).resolve().parents[1] / ".env"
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


def filas(redis: Redis) -> list[Queue]:
    return [Queue(nome, connection=redis) for nome in ORDEM_PRIORIDADE]


def main() -> None:
    _carregar_env()
    redis = Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:16379/0"))
    # TODO (Eng. de ML): worker.modelos.registro.carregar_em_uso() e checar orçamento de memória.
    classe_worker = SimpleWorker if sys.platform == "darwin" else Worker
    classe_worker(filas(redis), connection=redis).work(with_scheduler=False)


if __name__ == "__main__":
    main()
