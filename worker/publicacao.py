"""Função de publicação fornecida pelo Eng. de software e usada pelo Eng. de IA.

Cada evento é gravado em `resultados` (fonte da verdade) e publicado no canal da tarefa (entrega rápida).
"""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import TYPE_CHECKING

from contratos.eventos import EVENTO, Evento

from .filas import canal_tarefa

if TYPE_CHECKING:
    from redis import Redis

Gravador = Callable[[str, Evento], None]


def _sem_banco(tarefa_id: str, evento: Evento) -> None:  # pragma: no cover - substituído quando o banco existir
    """Fallback em memória/testes quando `DATABASE_URL` não está configurada."""


def gravador_postgres(database_url: str) -> Gravador:
    """Cria um gravador idempotente na tabela `resultados` (PRIMARY KEY (tarefa_id, ordem))."""
    import psycopg

    db_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    ordem_por_tarefa: dict[str, int] = {}

    def gravar(tarefa_id: str, evento: Evento) -> None:
        ordem = getattr(evento, "ordem", None)
        if ordem is None:
            atual = ordem_por_tarefa.get(tarefa_id, -1) + 1
            ordem = atual
            ordem_por_tarefa[tarefa_id] = atual
        else:
            ordem_por_tarefa[tarefa_id] = max(ordem_por_tarefa.get(tarefa_id, -1), int(ordem))
            # Eventos estruturais (status, aviso, concluido, erro) não devem colidir com ordem de Frase:
        if evento.tipo != "frase":
            # Usa faixa sequencial dedicada quando já existem frases, evitando sobrescrever ordem 0..N.
            with psycopg.connect(db_url, autocommit=True) as conn:
                row = conn.execute(
                    "SELECT COALESCE(MAX(ordem), -1) + 1 FROM resultados WHERE tarefa_id = %s",
                    (tarefa_id,),
                ).fetchone()
                ordem_real = int(row[0]) if row else 0
                versoes_json = (
                    json.dumps(evento.versoes.model_dump(), ensure_ascii=False)
                    if evento.tipo == "concluido"
                    else None
                )
                conn.execute(
                    "INSERT INTO resultados (tarefa_id, ordem, evento, versoes) VALUES (%s, %s, %s::jsonb, %s::jsonb) "
                    "ON CONFLICT (tarefa_id, ordem) DO NOTHING",
                    (tarefa_id, ordem_real, EVENTO.dump_json(evento).decode(), versoes_json),
                )
            return

        with psycopg.connect(db_url, autocommit=True) as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(ordem), -1) + 1 FROM resultados WHERE tarefa_id = %s",
                (tarefa_id,),
            ).fetchone()
            ordem_real = max(int(ordem), int(row[0]) if row else 0)
            conn.execute(
                "INSERT INTO resultados (tarefa_id, ordem, evento, versoes) VALUES (%s, %s, %s::jsonb, NULL) "
                "ON CONFLICT (tarefa_id, ordem) DO NOTHING",
                (tarefa_id, ordem_real, EVENTO.dump_json(evento).decode()),
            )

    return gravar


def publicar(redis: Redis, tarefa_id: str, evento: Evento, gravar: Gravador = _sem_banco) -> None:
    gravar(tarefa_id, evento)
    redis.publish(canal_tarefa(tarefa_id), EVENTO.dump_json(evento).decode())
