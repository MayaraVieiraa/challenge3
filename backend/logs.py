"""Logger JSON estruturado sem dados pessoais (RNF01 — manual: 'Logs sem dado pessoal')."""
from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

_CHAVES_PROIBIDAS = frozenset(
    {
        "texto",
        "pergunta",
        "resposta",
        "conteudo",
        "cpf",
        "cnpj",
        "email",
        "senha",
        "senha_hash",
        "nome",
        "endereco",
        "trecho_texto",
    }
)

_LOGGER = logging.getLogger("lexai.backend")


def sanitizar_campos(dados: dict[str, Any]) -> dict[str, Any]:
    """Remove qualquer campo que possa carregar texto de documento ou dado pessoal."""
    limpos: dict[str, Any] = {}
    for chave, valor in dados.items():
        if chave.lower() in _CHAVES_PROIBIDAS:
            continue
        if isinstance(valor, dict):
            limpos[chave] = sanitizar_campos(valor)
        else:
            limpos[chave] = valor
    return limpos


def montar_registro(evento: str, **campos: Any) -> str:
    payload = {
        "ts": datetime.now(UTC).isoformat(),
        "evento": evento,
        **sanitizar_campos(campos),
    }
    return json.dumps(payload, ensure_ascii=False)


def registrar_evento(evento: str, **campos: Any) -> str:
    linha = montar_registro(evento, **campos)
    _LOGGER.info(linha)
    return linha
