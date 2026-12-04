"""Métricas de operação para o painel de monitoramento (issue #40): latência até a primeira frase, espera na fila,
duração, falhas e memória do worker.

Tudo fica no Redis, em listas curtas (últimas `JANELA` tarefas por fila): não muda o esquema do banco e some sozinho.
**Só tempos e contagens**, nunca texto nem id do usuário (RNF01). Quem chama é `worker.publicacao.publicar`, a cada
evento; qualquer falha aqui é engolida, porque métrica nunca derruba tarefa.

O relógio começa quando a tarefa entrou na fila (`enqueued_at` do RQ). Fora de um job do RQ (testes, CLI), começa no
primeiro evento publicado.
"""
from __future__ import annotations

import time
from datetime import UTC, datetime

from redis import Redis

JANELA = 500  # tarefas guardadas por fila e métrica
PRAZO_TAREFA_S = 24 * 3600
PREFIXO = "lexai:metricas"


def _chave_tarefa(tarefa_id: str) -> str:
    return f"{PREFIXO}:tarefa:{tarefa_id}"


def chave_serie(fila: str, nome: str) -> str:
    return f"{PREFIXO}:{fila}:{nome}"


def chave_falhas(fila: str, dia: str | None = None) -> str:
    return f"{PREFIXO}:{fila}:falhas:{dia or f'{datetime.now(UTC):%Y-%m-%d}'}"


def _job_tempos() -> tuple[float | None, float | None]:
    """(entrou na fila, começou a rodar) do job atual do RQ, em segundos desde a época; (None, None) fora do RQ."""
    try:
        from rq import get_current_job

        job = get_current_job()
    except Exception:  # noqa: BLE001
        return None, None
    if job is None:
        return None, None

    def seg(d):
        return None if d is None else d.replace(tzinfo=d.tzinfo or UTC).timestamp()

    return seg(job.enqueued_at), seg(job.started_at)


def _anotar(redis: Redis, fila: str, nome: str, segundos: float) -> None:
    chave = chave_serie(fila, nome)
    redis.lpush(chave, round(segundos, 3))
    redis.ltrim(chave, 0, JANELA - 1)


def registrar_evento(redis: Redis, tarefa_id: str, seq: int, tipo: str, fila: str, agora: float | None = None) -> None:
    """Anota o tempo do evento. Chamado por `publicar`; nunca levanta exceção."""
    try:
        agora = time.time() if agora is None else agora
        chave = _chave_tarefa(tarefa_id)
        if seq == 1:
            entrou, comecou = _job_tempos()
            inicio = entrou or agora
            redis.hset(chave, mapping={"inicio": inicio, "fila": fila})
            redis.expire(chave, PRAZO_TAREFA_S)
            if entrou and comecou:
                _anotar(redis, fila, "espera_fila_s", comecou - entrou)
        marcado = redis.hget(chave, "inicio")
        if marcado is None:
            return
        decorrido = agora - float(marcado)
        if tipo == "frase" and redis.hsetnx(chave, "primeira_frase", agora):
            _anotar(redis, fila, "primeira_frase_s", decorrido)
        elif tipo == "concluido":
            _anotar(redis, fila, "duracao_s", decorrido)
            redis.delete(chave)
        elif tipo == "erro":
            redis.incr(chave_falhas(fila))
            redis.expire(chave_falhas(fila), 30 * 24 * 3600)
            redis.delete(chave)
    except Exception:  # noqa: BLE001 - métrica nunca derruba tarefa
        return


def memoria_mb() -> float:
    """Pico de memória residente deste processo, em MB (ru_maxrss: bytes no macOS, KB no Linux)."""
    import resource
    import sys

    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(pico / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)
