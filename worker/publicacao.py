"""Publica eventos em Redis e persiste uma sequência recuperável no banco quando disponível.

O pub/sub do Redis não guarda mensagens: quem conecta depois recupera eventos no banco e segue pelo canal.
Se o Postgres estiver fora, o evento ainda segue pelo canal; o worker registra o problema sem incluir o conteúdo.
"""
from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from typing import Any

from redis import Redis

from comum.log import registrador
from contratos.eventos import EVENTO, Evento

from .filas import DOCUMENTOS, canal_tarefa, historico_tarefa
from .metricas import registrar_evento

log = registrador("worker.publicacao")

Gravador = Callable[[str, int, Evento, str], None]
PRAZO_SEQ_S = 2 * 24 * 3600


def _sem_banco(tarefa_id: str, seq: int, evento: Evento, fila: str) -> None:
    """Usado nos testes e quando LEXAI_SEM_BANCO=1."""


class GravadorPostgres:
    """Grava cada evento em `resultados` sem deixar que indisponibilidade do banco bloqueie a entrega."""

    ESPERA_APOS_FALHA_S = 60

    def __init__(self, database_url: str):
        self.url = database_url.replace("postgresql+psycopg://", "postgresql://")
        self._conexao: Any = None
        self._falhou_em: float | None = None

    def _conectar(self):
        import psycopg

        if self._conexao is None or self._conexao.closed:
            self._conexao = psycopg.connect(self.url, connect_timeout=3, autocommit=True)
        return self._conexao

    def __call__(self, tarefa_id: str, seq: int, evento: Evento, fila: str) -> None:
        if self._falhou_em is not None and time.monotonic() - self._falhou_em < self.ESPERA_APOS_FALHA_S:
            return
        corpo = EVENTO.dump_python(evento, mode="json")
        versoes = corpo.get("versoes") if corpo.get("tipo") == "concluido" else None
        estado = {"concluido": "concluida", "erro": "falhou"}.get(corpo.get("tipo"), "processando")
        try:
            c = self._conectar()
            with c.transaction():
                c.execute("INSERT INTO tarefas (id, fila, estado) VALUES (%s, %s, %s) "
                          "ON CONFLICT (id) DO UPDATE SET estado = EXCLUDED.estado", (tarefa_id, fila, estado))
                c.execute("INSERT INTO resultados (tarefa_id, ordem, evento, versoes) VALUES (%s, %s, %s, %s) "
                          "ON CONFLICT DO NOTHING",
                          (tarefa_id, seq, json.dumps(corpo, ensure_ascii=False),
                           json.dumps(versoes) if versoes is not None else None))
        except Exception as e:  # noqa: BLE001 - falha no banco não deve derrubar a resposta ao usuário
            self._falhou_em = time.monotonic()
            self._conexao = None
            log.warning("resultados não gravados; segue só pelo canal",
                        extra={"tarefa": tarefa_id, "erro": type(e).__name__})


_PADRAO: Gravador | None = None


def gravador_padrao() -> Gravador:
    global _PADRAO
    if _PADRAO is None:
        url = os.getenv("DATABASE_URL")
        _PADRAO = GravadorPostgres(url) if url and os.getenv("LEXAI_SEM_BANCO") != "1" else _sem_banco
    return _PADRAO


def proximo_seq(redis: Redis, tarefa_id: str) -> int:
    chave = f"seq:{tarefa_id}"
    seq = int(redis.incr(chave))
    if seq == 1:
        redis.expire(chave, PRAZO_SEQ_S)
    return seq


def mensagem(seq: int, evento: Evento) -> str:
    return json.dumps({"seq": seq, **EVENTO.dump_python(evento, mode="json")}, ensure_ascii=False, separators=(",", ":"))


def publicar(redis: Redis, tarefa_id: str, evento: Evento, gravar: Gravador | None = None,
             fila: str = DOCUMENTOS) -> int:
    """Grava e publica um evento; devolve o `seq` dele."""
    seq = proximo_seq(redis, tarefa_id)
    (gravar or gravador_padrao())(tarefa_id, seq, evento, fila)
    dado = mensagem(seq, evento)
    # O histórico entra antes do canal (quem assina e depois lê a lista não perde nada) e expira como a sessão, porque
    # as frases trazem trechos do documento da pessoa.
    historico = historico_tarefa(tarefa_id)
    redis.rpush(historico, dado)
    redis.expire(historico, int(os.getenv("SESSAO_MINUTOS", "60")) * 60)
    redis.publish(canal_tarefa(tarefa_id), dado)
    registrar_evento(redis, tarefa_id, seq, evento.tipo, fila)  # painel (#40); nunca levanta
    return seq


def ler_mensagem(dado: bytes | str) -> tuple[int, Evento]:
    """Inverso de `mensagem`: separa o `seq` do evento (os contratos proíbem campo extra)."""
    corpo = json.loads(dado)
    seq = int(corpo.pop("seq", 0))
    return seq, EVENTO.validate_python(corpo)
