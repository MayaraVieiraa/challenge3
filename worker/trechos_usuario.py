"""Trechos do documento da pessoa (índice `trechos_usuario` do manual), para perguntas sobre o próprio documento.

**Função única de acesso:** `ler` sempre exige o id do usuário e devolve nada se o documento for de outra pessoa
(portão de isolamento). Os trechos já chegam mascarados (`worker/leitura/extracao.trechos_para_evidencia`).

**Onde ficam.** Sem conta nem opt-in (a demo de 04/12), os trechos ficam no Redis com prazo de uma sessão
(`SESSAO_MINUTOS`) e somem sozinhos: é o "sem opt-in, apagados ao fim da sessão" do manual. A tabela
`trechos_usuario` do Postgres (com embedding e FK para `contas`) entra quando houver login e opt-in (issues #92 e
#93); a interface abaixo não muda.
"""
from __future__ import annotations

import os

from redis import Redis

from contratos.agentes import DocumentoAnalisado

MAXIMO_TRECHOS = 200


def _chave(usuario_id: str, documento_id: str) -> str:
    return f"trechos_usuario:{usuario_id}:{documento_id}"


def prazo_s() -> int:
    return int(os.getenv("SESSAO_MINUTOS", "60")) * 60


def gravar(redis: Redis, usuario_id: str, documento_id: str, documento: DocumentoAnalisado) -> None:
    if not usuario_id or not documento_id:
        raise ValueError("trechos do usuário exigem o id do usuário e do documento")
    documento = documento.model_copy(update={"trechos": documento.trechos[:MAXIMO_TRECHOS]})
    redis.set(_chave(usuario_id, documento_id), documento.model_dump_json(), ex=prazo_s())


def ler(redis: Redis, usuario_id: str, documento_id: str) -> DocumentoAnalisado | None:
    """Documento `documento_id` **deste** usuário; None se não existir, expirou ou é de outra pessoa."""
    if not usuario_id or not documento_id:
        raise ValueError("trechos do usuário exigem o id do usuário e do documento")
    bruto = redis.get(_chave(usuario_id, documento_id))
    return DocumentoAnalisado.model_validate_json(bruto) if bruto is not None else None


def apagar(redis: Redis, usuario_id: str, documento_id: str | None = None) -> int:
    """Apaga um documento do usuário, ou todos (para o "apagar meus dados", issue #93)."""
    if not usuario_id:
        raise ValueError("apagar exige o id do usuário")
    if documento_id is not None:
        return int(redis.delete(_chave(usuario_id, documento_id)))
    chaves = list(redis.scan_iter(match=_chave(usuario_id, "*")))
    return int(redis.delete(*chaves)) if chaves else 0
