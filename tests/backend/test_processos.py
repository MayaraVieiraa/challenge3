"""Consulta de processo pelo app, com o DataJud simulado e número fictício."""
from contextlib import nullcontext

from fastapi.testclient import TestClient

from backend import banco, main, processos
from backend.config import config
from backend.main import app, conta_com_termos, usuario_atual

cliente = TestClient(app)


def numero():
    seq, ano, origem = "0000002", "2026", "0001"
    return f"{seq}{98 - int(seq + ano + '510' + origem + '00') % 97:02d}{ano}510{origem}"


def preparar(monkeypatch, status=200, fontes=()):
    chamadas = []

    def enviar(url, corpo, chave):
        chamadas.append((url, chave))
        return status, {"hits": {"hits": [{"_source": f} for f in fontes]}}

    processos._cache.clear()
    monkeypatch.setitem(app.dependency_overrides, conta_com_termos, lambda: "conta-1")
    monkeypatch.setattr(config, "datajud_api_key", "APIKey chave==")
    monkeypatch.setattr(processos.consultar, "__defaults__", (enviar,))
    return chamadas


def consultar(n):
    return cliente.post("/processos/consultar", json={"numero": n})


def test_consulta_devolve_movimentos_e_usa_o_cache(monkeypatch):
    n = numero()
    chamadas = preparar(monkeypatch, fontes=[{"numeroProcesso": n, "grau": "G1", "movimentos": [{"nome": "Sentença"}]}])
    r = consultar(n)
    assert r.status_code == 200 and r.json()["instancias"][0]["movimentos"][0]["nome"] == "Sentença"
    assert consultar(n).status_code == 200 and len(chamadas) == 1
    assert chamadas[0] == ("https://api-publica.datajud.cnj.jus.br/api_publica_trt10/_search", "chave==")


def test_numero_invalido_limite_e_falta_de_chave(monkeypatch):
    preparar(monkeypatch, status=429)
    assert consultar("123").status_code == 422
    assert consultar(numero()).status_code == 429
    monkeypatch.setattr(config, "datajud_api_key", "")
    assert consultar(numero()).status_code == 503


def test_sem_conta_nao_consulta_o_datajud(monkeypatch):
    chamadas = preparar(monkeypatch)
    monkeypatch.delitem(app.dependency_overrides, conta_com_termos)
    monkeypatch.setitem(app.dependency_overrides, usuario_atual, lambda: "anonimo")
    r = consultar(numero())
    assert r.status_code == 401 and not chamadas


def test_conta_sem_aceite_dos_termos_nao_consulta_o_datajud(monkeypatch):
    chamadas = preparar(monkeypatch)
    monkeypatch.delitem(app.dependency_overrides, conta_com_termos)
    monkeypatch.setitem(app.dependency_overrides, usuario_atual, lambda: "conta-1")
    monkeypatch.setattr(main, "_conectar_db", lambda: nullcontext(object()))
    monkeypatch.setattr(banco, "termos_aceitos", lambda conn, conta: False)
    assert consultar(numero()).status_code == 403 and not chamadas
    monkeypatch.setattr(banco, "termos_aceitos", lambda conn, conta: True)
    assert consultar(numero()).status_code == 200 and len(chamadas) == 1
