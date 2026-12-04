"""Acesso ao PostgreSQL do backend (sem importar bibliotecas de ML).

Inclui: contas, sessões com expiração, consentimentos, tarefas, resultados para reconexão SSE,
a função única de acesso a `trechos_usuario` (exige `conta_id`) e "apagar meus dados" (RNF01).
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from backend.auth import gerar_hash_senha, verificar_senha

# Muda sempre que o texto aceito na tela mudar (frontend/src/termos.ts): quem aceitou a versão anterior aceita de novo.
VERSAO_TERMOS = "2026-12-04-rascunho"
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class ContaExistente(Exception):
    """Já há conta com o e-mail informado."""


def criar_conta(conn: Any, email: str, senha: str) -> str:
    """Cria a conta de quem aceitou os termos vigentes; o chamador confere o aceite antes."""
    email_norm = email.strip().lower()
    if not _EMAIL.fullmatch(email_norm):
        raise ValueError("E-mail inválido.")
    senha_hash = gerar_hash_senha(senha)
    row = conn.execute(
        "INSERT INTO contas (email, senha_hash, termos_versao, termos_aceitos_em) VALUES (%s, %s, %s, now()) "
        "ON CONFLICT (email) DO NOTHING RETURNING id::text",
        (email_norm, senha_hash, VERSAO_TERMOS),
    ).fetchone()
    if not row:
        raise ContaExistente
    return str(row[0])


def aceitar_termos(conn: Any, conta_id: str) -> None:
    conn.execute(
        "UPDATE contas SET termos_versao = %s, termos_aceitos_em = now() WHERE id = %s::uuid",
        (VERSAO_TERMOS, conta_id),
    )


def termos_aceitos(conn: Any, conta_id: str) -> bool:
    row = conn.execute("SELECT termos_versao FROM contas WHERE id = %s::uuid", (conta_id,)).fetchone()
    return bool(row) and row[0] == VERSAO_TERMOS


def autenticar_conta(conn: Any, email: str, senha: str) -> str | None:
    email_norm = email.strip().lower()
    row = conn.execute(
        "SELECT id::text, senha_hash FROM contas WHERE email = %s",
        (email_norm,),
    ).fetchone()
    if not row:
        return None
    conta_id, senha_hash = row
    return str(conta_id) if verificar_senha(senha, senha_hash) else None


def criar_sessao(conn: Any, conta_id: str, minutos: int = 60) -> tuple[str, datetime]:
    expira = datetime.now(UTC) + timedelta(minutes=minutos)
    row = conn.execute(
        "INSERT INTO sessoes (conta_id, expira_em) VALUES (%s::uuid, %s) RETURNING id::text",
        (conta_id, expira),
    ).fetchone()
    return str(row[0]), expira


def _token_valido(token_sessao: str) -> bool:
    """O token é o id (uuid) da sessão; qualquer outra coisa é sessão inválida (401), não erro do banco (500)."""
    try:
        uuid.UUID(str(token_sessao))
        return True
    except ValueError:
        return False


def validar_sessao(conn: Any, token_sessao: str) -> str | None:
    if not _token_valido(token_sessao):
        return None
    row = conn.execute(
        "SELECT conta_id::text FROM sessoes WHERE id = %s::uuid AND expira_em > now()",
        (token_sessao,),
    ).fetchone()
    return str(row[0]) if row else None


def revogar_sessao(conn: Any, token_sessao: str) -> None:
    if not _token_valido(token_sessao):
        return
    conn.execute("DELETE FROM sessoes WHERE id = %s::uuid", (token_sessao,))


def registrar_tarefa_e_consentimento(
    conn: Any,
    *,
    tarefa_id: str,
    conta_id: str | None,
    fila: str,
    guardar: bool,
    prazo_exclusao: datetime | None = None,
    original_chave: str | None = None,
) -> None:
    conta_param = None if (not conta_id or conta_id == "anonimo") else conta_id
    conn.execute(
        # ON CONFLICT: o worker pode pegar a tarefa e gravar o primeiro evento antes desta linha (worker/publicacao.py
        # cria a tarefa sem dono); aqui o dono e a chave do original prevalecem, e o estado do worker fica.
        "INSERT INTO tarefas (id, conta_id, fila, estado, original_chave) "
        "VALUES (%s, %s::uuid, %s, 'na_fila', %s) "
        "ON CONFLICT (id) DO UPDATE SET conta_id = EXCLUDED.conta_id, original_chave = EXCLUDED.original_chave",
        (tarefa_id, conta_param, fila, original_chave),
    )
    if conta_param is not None:
        conn.execute(
            "INSERT INTO consentimentos (conta_id, tarefa_id, guardar, prazo_exclusao) "
            "VALUES (%s::uuid, %s, %s, %s)",
            (conta_param, tarefa_id, guardar, prazo_exclusao),
        )


def verificar_dono_tarefa(conn: Any, tarefa_id: str, conta_id: str) -> bool:
    row = conn.execute(
        "SELECT conta_id::text FROM tarefas WHERE id = %s",
        (tarefa_id,),
    ).fetchone()
    if not row:
        return False
    dono = row[0]
    return dono is None or str(dono) == str(conta_id)


def ler_resultados_desde(conn: Any, tarefa_id: str, ultimo_ordem: int = -1) -> list[dict[str, Any]]:
    """Retorna eventos gravados no banco a partir de `ultimo_ordem` para reconexão do SSE."""
    rows = conn.execute(
        "SELECT ordem, evento FROM resultados WHERE tarefa_id = %s AND ordem > %s ORDER BY ordem ASC",
        (tarefa_id, ultimo_ordem),
    ).fetchall()
    saida: list[dict[str, Any]] = []
    for ordem, ev in rows:
        item = json.loads(ev) if isinstance(ev, str) else dict(ev)
        item.setdefault("_ordem_banco", int(ordem))
        saida.append(item)
    return saida


def ler_trechos_usuario(
    conn: Any, conta_id: str, *, tarefa_id: str | None = None, limite: int = 20
) -> list[dict[str, Any]]:
    """Função única de leitura de `trechos_usuario`: exige `conta_id` não vazio (isolamento LGPD)."""
    if not isinstance(conta_id, str) or not conta_id.strip() or conta_id == "anonimo":
        raise ValueError("conta_id autenticado obrigatório para acessar trechos_usuario.")
    if tarefa_id:
        rows = conn.execute(
            "SELECT id, tarefa_id, parte, texto, posicao FROM trechos_usuario "
            "WHERE conta_id = %s::uuid AND tarefa_id = %s AND (expira_em IS NULL OR expira_em > now()) "
            "ORDER BY id LIMIT %s",
            (conta_id, tarefa_id, limite),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, tarefa_id, parte, texto, posicao FROM trechos_usuario "
            "WHERE conta_id = %s::uuid AND (expira_em IS NULL OR expira_em > now()) "
            "ORDER BY id LIMIT %s",
            (conta_id, limite),
        ).fetchall()
    return [
        dict(id=r[0], tarefa_id=r[1], parte=r[2], texto=r[3], posicao=r[4])
        for r in rows
    ]


def listar_tarefas(conn: Any, conta_id: str) -> list[str]:
    rows = conn.execute("SELECT id FROM tarefas WHERE conta_id = %s::uuid", (conta_id,)).fetchall()
    return [str(r[0]) for r in rows]


def apagar_dados_usuario(
    conn: Any,
    conta_id: str,
    *,
    armazenamento: Any = None,
) -> dict[str, int]:
    """Apaga originais no MinIO, trechos, resultados, tarefas, consentimentos, sessões e conta (RNF01)."""
    if not isinstance(conta_id, str) or not conta_id.strip() or conta_id == "anonimo":
        raise ValueError("conta_id autenticado obrigatório para apagar dados.")

    originais_removidos = armazenamento.apagar_usuario(conta_id) if armazenamento is not None else 0

    conn.execute("DELETE FROM trechos_usuario WHERE conta_id = %s::uuid", (conta_id,))
    conn.execute(
        "DELETE FROM resultados WHERE tarefa_id IN (SELECT id FROM tarefas WHERE conta_id = %s::uuid)",
        (conta_id,),
    )
    conn.execute("DELETE FROM tarefas WHERE conta_id = %s::uuid", (conta_id,))
    conn.execute("DELETE FROM consentimentos WHERE conta_id = %s::uuid", (conta_id,))
    conn.execute("DELETE FROM sessoes WHERE conta_id = %s::uuid", (conta_id,))
    conn.execute("DELETE FROM contas WHERE id = %s::uuid", (conta_id,))
    return {"originais_removidos": originais_removidos, "conta_removida": 1}
