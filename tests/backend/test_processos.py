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
    monkeypatch.setattr(processos.consultar, "__defaults__", (enviar, lambda _s: None))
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


def test_consulta_traz_a_explicacao_dos_andamentos_sem_llm(monkeypatch):
    n = numero()
    movimentos = [{"nome": "Distribuição", "dataHora": "2026-01-10T10:00:00.000Z"},
                  {"nome": "Procedência em Parte", "dataHora": "2026-06-02T10:00:00.000Z"},
                  {"nome": "Recurso Ordinário", "dataHora": "2026-06-20T10:00:00.000Z"}]
    preparar(monkeypatch, fontes=[{"numeroProcesso": n, "grau": "G1", "movimentos": movimentos}])
    e = consultar(n).json()["explicacao"]
    assert e["ultima"]["nome"] == "Recurso Ordinário" and e["ultima"]["id"] == "M3"
    assert any("procedente em parte" in a["texto"] and a["refs"] == ["M2"] for a in e["permitem_concluir"])
    assert any("sem registro posterior do julgamento" in a["texto"] for a in e["permitem_concluir"])
    assert any("fundamentos" in t for t in e["nao_permitem_concluir"])


def test_sem_movimentacao_com_data_nao_ha_explicacao(monkeypatch):
    n = numero()
    preparar(monkeypatch, fontes=[{"numeroProcesso": n, "grau": "G1", "movimentos": [{"nome": "Sentença"}]}])
    assert consultar(n).json()["explicacao"] is None


def test_explicacao_processual_fica_em_comum_e_o_worker_reusa():
    from comum import explicacao_processual as comum_
    from worker.evidencia.consulta_processual import explicacao as worker_

    assert worker_.analisar is comum_.analisar and worker_.CATALOGO is comum_.CATALOGO


def test_cada_andamento_vem_com_o_significado_para_o_botao_explicar(monkeypatch):
    n = numero()
    preparar(monkeypatch, fontes=[{"numeroProcesso": n, "grau": "G1", "movimentos": [
        {"nome": "Remessa", "dataHora": "2026-07-03T10:00:00.000Z"},
        {"nome": "Conclusão", "dataHora": "2026-07-01T10:00:00.000Z"}]}])
    movs = consultar(n).json()["instancias"][0]["movimentos"]
    assert movs[0]["rotulo"] == "Remessa" and "enviado a outro órgão" in movs[0]["significado"]
    assert "não quer dizer que o processo terminou" in movs[1]["significado"]


def test_429_passageiro_tenta_de_novo_e_consulta(monkeypatch):
    n = numero()
    respostas = iter([(429, {}), (200, {"hits": {"hits": [{"_source": {"numeroProcesso": n, "grau": "G1"}}]}})])
    esperas = []
    processos._cache.clear()
    monkeypatch.setitem(app.dependency_overrides, conta_com_termos, lambda: "conta-1")
    monkeypatch.setattr(config, "datajud_api_key", "APIKey chave==")
    monkeypatch.setattr(processos.consultar, "__defaults__", (lambda *_a: next(respostas), esperas.append))
    r = consultar(n)
    assert r.status_code == 200 and r.json()["encontrado"] is True and esperas == [3]


def test_429_insistente_desiste_depois_de_tres_tentativas(monkeypatch):
    chamadas = preparar(monkeypatch, status=429)
    r = consultar(numero())
    assert r.status_code == 429 and len(chamadas) == 3


def test_resumo_comeca_pelo_que_e_o_processo(monkeypatch):
    n = numero()
    preparar(monkeypatch, fontes=[{"numeroProcesso": n, "grau": "G1", "classe": {"nome": "Cumprimento de sentença"},
                                   "orgaoJulgador": {"nome": "12ª Vara do Trabalho de Brasília - DF"},
                                   "assuntos": [{"nome": "Execução Provisória"}],
                                   "movimentos": [{"nome": "Liquidação iniciada", "dataHora": "2026-02-04T10:00:00Z"}]}])
    resumo = consultar(n).json()["explicacao"]["resumo"]
    assert resumo[0]["texto"].startswith('É um processo de "Cumprimento de sentença" (1º grau, 12ª Vara')
    assert "cobrança de uma decisão que já foi tomada" in resumo[0]["texto"] and resumo[0]["fonte"].startswith("DataJud")
    assert "art. 899" in resumo[1]["texto"] and "Se houver recurso" in resumo[1]["texto"]


def test_resumo_destaca_a_decisao_recente_e_a_publicacao(monkeypatch):
    n = numero()
    movimentos = [{"nome": "Petição", "dataHora": "2026-09-25T10:00:00Z"},
                  {"nome": "Publicação", "dataHora": "2026-09-22T10:00:00Z"},
                  {"nome": "Outras Decisões", "dataHora": "2026-09-21T11:00:00Z"},
                  {"nome": "Conclusão", "dataHora": "2026-09-21T10:00:00Z"}]
    preparar(monkeypatch, fontes=[{"numeroProcesso": n, "grau": "G1", "movimentos": movimentos}])
    textos = [f["texto"] for f in consultar(n).json()["explicacao"]["resumo"]]
    assert textos[0].startswith("O DataJud trouxe 4 movimentações.")
    assert any(t.startswith('Em 21/09/2026, o juiz registrou uma decisão ("Outras Decisões")') for t in textos)
    assert any("publicada no Diário de Justiça em 22/09/2026" in t and "abre prazo" in t for t in textos)


def test_toda_frase_do_resumo_com_andamento_tem_o_andamento_citado(monkeypatch):
    n = numero()
    movimentos = [{"nome": "Publicação", "dataHora": "2026-09-22T10:00:00Z"},
                  {"nome": "Outras Decisões", "dataHora": "2026-09-21T11:00:00Z"}]
    preparar(monkeypatch, fontes=[{"numeroProcesso": n, "grau": "G1", "movimentos": movimentos}])
    e = consultar(n).json()["explicacao"]
    refs = {r for f in e["resumo"] for r in f["refs"]}
    assert refs and refs <= set(e["citadas"])
