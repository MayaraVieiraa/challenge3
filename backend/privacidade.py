"""Dados da pessoa no Redis: dono de cada tarefa (isolamento) e limpeza para o "apagar meus dados" (RNF01).

O Postgres é apagado em `backend/banco.py`; aqui fica o que vive só na fila: eventos publicados (trazem trechos do
documento), trechos para perguntas, tarefas ainda na fila e o arquivo de entrada delas. Nada aqui importa ML.
"""
from __future__ import annotations

from pathlib import Path

from redis import Redis
from rq.exceptions import NoSuchJobError
from rq.job import Job

from worker import trechos_usuario
from worker.filas import historico_tarefa

ANONIMO = "anonimo"


def chave_dono(tarefa_id: str) -> str:
    return f"dono:{tarefa_id}"


def _tarefas(usuario_id: str) -> str:
    return f"tarefas_usuario:{usuario_id}"


def registrar_dono(redis: Redis, tarefa_id: str, usuario_id: str, prazo_s: int) -> None:
    redis.set(chave_dono(tarefa_id), usuario_id, ex=prazo_s)
    if usuario_id != ANONIMO:
        redis.sadd(_tarefas(usuario_id), tarefa_id)
        redis.expire(_tarefas(usuario_id), prazo_s)


def pode_ler(dono: bytes | None, usuario_id: str) -> bool:
    """Tarefa de conta só é lida pela própria conta. Tarefa anônima (ou já sem registro) é lida por quem tem o id,
    um uuid aleatório entregue só a quem a criou."""
    return dono is None or dono.decode() in (ANONIMO, usuario_id)


def apagar_do_redis(redis: Redis, usuario_id: str, tarefas_do_banco: list[str] | None = None) -> dict[str, int]:
    if not usuario_id or usuario_id == ANONIMO:
        raise ValueError("conta autenticada obrigatória para apagar dados")
    tarefas = {t.decode() for t in redis.smembers(_tarefas(usuario_id))} | set(tarefas_do_banco or [])
    for tarefa_id in tarefas:
        try:
            job = Job.fetch(tarefa_id, connection=redis)
        except NoSuchJobError:
            job = None
        if job is not None:
            caminho = str(job.kwargs.get("caminho", ""))
            if caminho and not caminho.startswith("minio://"):
                Path(caminho).unlink(missing_ok=True)
            job.delete()
        redis.delete(historico_tarefa(tarefa_id), chave_dono(tarefa_id))
    documentos = trechos_usuario.apagar(redis, usuario_id)
    redis.delete(_tarefas(usuario_id))
    return {"tarefas_removidas": len(tarefas), "documentos_removidos": documentos}
