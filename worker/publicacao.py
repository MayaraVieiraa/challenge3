"""Função de publicação fornecida pelo Eng. de software e usada pelo Eng. de IA.

Cada evento recebe um número de sequência por tarefa (`seq`), é gravado em `resultados` (fonte da verdade) e publicado
no canal da tarefa (entrega rápida). O pub/sub do Redis não guarda mensagem: quem conecta depois lê do banco o que
perdeu (`GET /tarefas/{id}/eventos?desde=<seq>`, issue #87) e segue pelo canal, descartando `seq` já recebido.

Na mensagem publicada, `seq` vai junto do evento (`{"seq": 3, "tipo": "frase", ...}`); não confundir com
`Frase.ordem`, que numera só as frases. O banco nunca derruba a resposta: se o Postgres estiver fora, o evento segue
pelo canal e o worker registra um aviso no log (sem texto do evento, RNF01).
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

from .filas import DOCUMENTOS, canal_tarefa
from .metricas import registrar_evento

log = registrador("worker.publicacao")

# (tarefa_id, seq, evento, fila) -> None
Gravador = Callable[[str, int, Evento, str], None]

PRAZO_SEQ_S = 2 * 24 * 3600  # o contador some do Redis depois de dois dias; o banco guarda a sequência


def _sem_banco(tarefa_id: str, seq: int, evento: Evento, fila: str) -> None:
    """Usado nos testes e quando LEXAI_SEM_BANCO=1."""


class GravadorPostgres:
    """Grava cada evento em `resultados`. Cria a linha da tarefa se o backend ainda não criou (FK de resultados)."""

    ESPERA_APOS_FALHA_S = 60  # depois de uma falha de conexão, não tenta de novo a cada evento

    def __init__(self, database_url: str):
        # o SQLAlchemy do backend usa "postgresql+psycopg://"; o psycopg puro quer "postgresql://"
        self.url = database_url.replace("postgresql+psycopg://", "postgresql://")
        self._conexao: Any = None  # psycopg.Connection, importado só no worker
        self._falhou_em: float | None = None  # monotonic() da última falha; None = nunca falhou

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
        except Exception as e:  # o banco nunca derruba a resposta ao usuário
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
    # JSON compacto: o backend reconhece o fim da tarefa por `"tipo":"concluido"`
    return json.dumps({"seq": seq, **EVENTO.dump_python(evento, mode="json")}, ensure_ascii=False, separators=(",", ":"))


def publicar(redis: Redis, tarefa_id: str, evento: Evento, gravar: Gravador | None = None,
             fila: str = DOCUMENTOS) -> int:
    """Grava e publica um evento; devolve o `seq` dele."""
    seq = proximo_seq(redis, tarefa_id)
    (gravar or gravador_padrao())(tarefa_id, seq, evento, fila)
    redis.publish(canal_tarefa(tarefa_id), mensagem(seq, evento))
    registrar_evento(redis, tarefa_id, seq, evento.tipo, fila)  # painel (#40); nunca levanta
    return seq


def ler_mensagem(dado: bytes | str) -> tuple[int, Evento]:
    """Inverso de `mensagem`: separa o `seq` do evento (os contratos proíbem campo extra)."""
    corpo = json.loads(dado)
    seq = int(corpo.pop("seq", 0))
    return seq, EVENTO.validate_python(corpo)
