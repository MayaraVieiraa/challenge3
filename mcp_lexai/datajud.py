"""Cliente do DataJud para o MCP; a interpretação é a mesma do backend (comum/datajud.py).

A chave pública vem de `DATAJUD_API_KEY` (o CNJ a publica na wiki do DataJud e pode trocá-la).
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import anyio
import httpx

from comum.datajud import (
    INTERVALO_S,
    SEM_CHAVE,
    URL,
    ConsultaRecusada,
    Processo,
    conferir_status,
    corpo_busca,
    interpretar_numero,
    montar,
)

__all__ = ["URL", "ConsultaRecusada", "Processo", "chave_api", "consultar", "interpretar_numero"]
ARQUIVO_ENV = Path(__file__).resolve().parents[1] / ".env"
_trava = anyio.Lock()
_ultima = 0.0


def chave_api() -> str:
    """`DATAJUD_API_KEY` do ambiente ou, se vazia, do `.env` do projeto (ignorado pelo git): aplicativos abertos pela
    interface gráfica não herdam o `export` do terminal."""
    if chave := os.getenv("DATAJUD_API_KEY", "").strip():
        return chave
    try:
        linhas = ARQUIVO_ENV.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for linha in linhas:
        nome, igual, valor = linha.partition("=")
        if igual and nome.strip() == "DATAJUD_API_KEY":
            return valor.strip().strip("\"'").removeprefix("APIKey ").strip()
    return ""


def cliente_http() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=URL, timeout=30, trust_env=False)


async def consultar(numero: str, maximo_movimentos: int = 20) -> Processo:
    global _ultima
    digitos, tribunal = interpretar_numero(numero)
    chave = chave_api()
    if not chave:
        raise ConsultaRecusada(SEM_CHAVE)
    async with _trava:
        await anyio.sleep(max(0.0, _ultima + INTERVALO_S - time.monotonic()))
        _ultima = time.monotonic()
    try:
        async with cliente_http() as http:
            r = await http.post(f"/api_publica_{tribunal}/_search", headers={"Authorization": f"APIKey {chave}"},
                                json=corpo_busca(digitos))
        conferir_status(r.status_code)
        resposta = r.json()
    except ConsultaRecusada:
        raise
    except (httpx.HTTPError, ValueError) as e:
        raise ConsultaRecusada(f"Não consegui consultar o DataJud agora ({type(e).__name__}).") from e
    return montar(digitos, tribunal, resposta, maximo_movimentos)
