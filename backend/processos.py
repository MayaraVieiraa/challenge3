"""Consulta de processo no DataJud para o app. Só biblioteca padrão na rede (o grupo `backend` não traz cliente HTTP).

A chave pública é uma só para todos: as consultas são espaçadas e o resultado fica 5 minutos na memória.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

from comum import datajud

VALIDADE_S = 300
# Como o cliente do worker (worker/evidencia/datajud/cliente.py): 429 e falhas passageiras ganham mais duas tentativas.
ESPERAS = (3, 8)
REPETIR = {-1, 429, 502, 503, 504}
_trava = threading.Lock()
_ultima = 0.0
_cache: dict[str, tuple[float, datajud.Processo]] = {}


def _enviar(url: str, corpo: dict, chave: str) -> tuple[int, dict]:
    pedido = urllib.request.Request(url, data=json.dumps(corpo).encode(), method="POST",
                                    headers={"Authorization": f"APIKey {chave}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {}


def consultar(numero: str, chave: str, enviar=_enviar, dormir=time.sleep) -> datajud.Processo:
    global _ultima
    digitos, tribunal = datajud.interpretar_numero(numero)
    chave = chave.strip().removeprefix("APIKey ").strip()
    if not chave:
        raise datajud.ConsultaRecusada(datajud.SEM_CHAVE, 503)
    with _trava:
        agora = time.monotonic()
        for velho in [k for k, (quando, _) in _cache.items() if agora - quando > VALIDADE_S]:
            del _cache[velho]
        if digitos in _cache:
            return _cache[digitos][1]
        time.sleep(max(0.0, _ultima + datajud.INTERVALO_S - agora))
        _ultima = time.monotonic()
    status, resposta = 0, {}
    for espera in (*ESPERAS, None):
        try:
            status, resposta = enviar(f"{datajud.URL}/api_publica_{tribunal}/_search", datajud.corpo_busca(digitos), chave)
        except (OSError, ValueError) as e:
            if espera is None:
                raise datajud.ConsultaRecusada(f"Não consegui consultar o DataJud agora ({type(e).__name__}).", 502) from e
            status = -1
        if status not in REPETIR or espera is None:
            break
        dormir(espera)   # o CNJ limita a chave pública, que é a mesma para todos: esperar costuma bastar
    datajud.conferir_status(status)
    processo = datajud.montar(digitos, tribunal, resposta, 100)
    with _trava:
        _cache[digitos] = (time.monotonic(), processo)
    return processo
