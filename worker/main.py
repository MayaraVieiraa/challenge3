"""Executa o worker: `uv run --group worker python -m worker.main`.

Só o worker carrega modelos. Ao iniciar, carrega do MLflow as versões marcadas "em uso" (worker/modelos).
"""
import os
import sys
from pathlib import Path

from redis import Redis
from rq import Queue, SimpleWorker, Worker

from comum.log import configurar, registrador

from .filas import ORDEM_PRIORIDADE
from .modelos.registro import em_uso

log = registrador("worker")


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


def classe_worker(plataforma: str = sys.platform) -> type[Worker]:
    """No macOS o `fork` por tarefa aborta o processo filho (SIGABRT) quando o PyTorch consulta a GPU (Metal): lá as
    tarefas rodam no próprio processo, que também mantém os modelos carregados entre elas."""
    return SimpleWorker if plataforma == "darwin" else Worker


def bater(redis: Redis) -> None:
    """Batimento para o healthcheck do contêiner (worker/saude.py)."""
    import threading

    from .metricas import memoria_mb
    from .saude import INTERVALO, VALIDADE, chave

    def laco():
        while True:
            try:
                redis.set(chave(), memoria_mb(), ex=VALIDADE)  # o valor é o pico de memória, para o painel (#40)
            except Exception:  # noqa: BLE001 - Redis fora: o healthcheck vai acusar
                log.warning("sem batimento: Redis não respondeu")
            threading.Event().wait(INTERVALO)

    threading.Thread(target=laco, daemon=True, name="batimento").start()


def aquecer(montar_orquestrador=None) -> bool:
    """Monta o sistema multiagente e carrega a LLM antes da 1ª tarefa, para a primeira pergunta não pagar a carga dos
    modelos. Falha aqui não impede o worker de subir: a tarefa carrega o que faltar, como antes."""
    import time

    t0 = time.perf_counter()
    try:
        if montar_orquestrador is None:
            from .pipelines import _orquestrador as montar_orquestrador
        orq = montar_orquestrador()
        llm = getattr(orq.agentes.get("analise"), "llm", None)
        if llm is not None and hasattr(llm, "aquecer"):
            llm.aquecer()
    except Exception:  # noqa: BLE001 - Ollama fechado ou modelo ausente: a 1ª tarefa mostra o erro ao usuário
        log.warning("aquecimento falhou; os modelos carregam na primeira tarefa", exc_info=True)
        return False
    log.info("modelos aquecidos", extra={"segundos": round(time.perf_counter() - t0, 1)})
    return True


def main() -> None:
    _carregar_env()
    # socket_timeout=None: o redis-py 8 usa 5 s por padrão e corta a espera bloqueante da fila do RQ (BLPOP),
    # deixando o worker em "Timeout reading" sem nunca pegar tarefa; health_check_interval mantém a conexão viva.
    redis = Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:16379/0"), socket_timeout=None,
                           health_check_interval=30)
    configurar("worker")
    for nome, m in em_uso().items():  # resolve uma vez; os pesos carregam na primeira tarefa
        log.info("modelo em uso", extra={"modelo": nome, "versao": m.rotulo, "origem_versao": m.origem})
    bater(redis)
    if os.getenv("WORKER_AQUECER", "1") == "1":
        aquecer()
    classe_worker()(filas(redis), connection=redis).work(with_scheduler=False)


if __name__ == "__main__":
    main()
