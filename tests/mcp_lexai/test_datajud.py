"""Consulta ao DataJud com resposta simulada e número fictício (dígito verificador calculado no teste)."""
import json

import httpx
import pytest

pytest.importorskip("mcp", reason="instale mcp_lexai/requirements.txt")
from mcp_lexai import datajud  # noqa: E402

from .test_servidor import chamar  # noqa: E402


def numero(justica="5", tribunal="10"):
    seq, ano, origem = "0000001", "2026", "0001"
    dv = 98 - int(seq + ano + justica + tribunal + origem + "00") % 97
    return f"{seq}{dv:02d}{ano}{justica}{tribunal}{origem}"


def simular(monkeypatch, fontes, status=200):
    pedidos = []

    def responder(req):
        pedidos.append(req)
        return httpx.Response(status, json={"hits": {"hits": [{"_source": f} for f in fontes]}})

    monkeypatch.setenv("DATAJUD_API_KEY", "chave-de-teste")
    monkeypatch.setattr(datajud, "cliente_http",
                        lambda: httpx.AsyncClient(base_url=datajud.URL, transport=httpx.MockTransport(responder)))
    return pedidos


def test_numero_e_validado_e_define_o_tribunal():
    n = numero()
    assert datajud.interpretar_numero(f"{n[:7]}-{n[7:9]}.{n[9:13]}.5.10.{n[16:]}") == (n, "trt10")
    assert datajud.interpretar_numero(numero(tribunal="00"))[1] == "tst"
    errado = n[:7] + f"{(int(n[7:9]) + 1) % 100:02d}" + n[9:]
    for ruim in (errado, numero(justica="8"), "123", "Maria da Silva"):
        with pytest.raises(datajud.ConsultaRecusada):
            datajud.interpretar_numero(ruim)


def test_devolve_so_metadados_publicos_com_movimentos_recentes_primeiro(monkeypatch):
    n = numero()
    publico = {"numeroProcesso": n, "grau": "G1", "classe": {"nome": "Ação Trabalhista"},
               "orgaoJulgador": {"nome": "1ª Vara"}, "assuntos": [{"nome": "Horas Extras"}],
               "partes": [{"nome": "FULANO"}],
               "movimentos": [{"nome": "Distribuição", "dataHora": "2026-01-01"},
                              {"nome": "Sentença", "dataHora": "2026-05-01"}]}
    pedidos = simular(monkeypatch, [publico, {"numeroProcesso": n, "nivelSigilo": 1, "grau": "G2"}])
    dados = chamar("consultar_processo", {"numero": n, "maximo_movimentos": 1}).structured_content
    assert dados["encontrado"] and [i["grau"] for i in dados["instancias"]] == ["G1"]
    assert dados["instancias"][0]["movimentos"][0]["nome"] == "Sentença"
    assert dados["instancias"][0]["total_movimentos"] == 2
    assert "FULANO" not in json.dumps(dados) and any("sigilo" in a for a in dados["avisos"])
    assert pedidos[0].url.path == "/api_publica_trt10/_search"
    assert pedidos[0].headers["Authorization"] == "APIKey chave-de-teste"


def test_sem_chave_e_chave_recusada(monkeypatch, tmp_path):
    monkeypatch.delenv("DATAJUD_API_KEY", raising=False)
    monkeypatch.setattr(datajud, "ARQUIVO_ENV", tmp_path / ".env")
    r = chamar("consultar_processo", {"numero": numero()})
    assert r.is_error and "DATAJUD_API_KEY" in r.content[0].text
    simular(monkeypatch, [], status=401)
    r = chamar("consultar_processo", {"numero": numero()})
    assert r.is_error and "recusou a chave" in r.content[0].text


def test_chave_pode_vir_do_env_do_projeto(monkeypatch, tmp_path):
    monkeypatch.setenv("DATAJUD_API_KEY", "")
    monkeypatch.setattr(datajud, "ARQUIVO_ENV", tmp_path / ".env")
    (tmp_path / ".env").write_text("OUTRA=1\nDATAJUD_API_KEY=APIKey abc==\n")
    assert datajud.chave_api() == "abc=="


def test_limite_de_requisicoes_tem_mensagem_propria(monkeypatch):
    simular(monkeypatch, [], status=429)
    r = chamar("consultar_processo", {"numero": numero()})
    assert r.is_error and "429" in r.content[0].text
