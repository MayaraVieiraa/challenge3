"""Cliente Ollama dos agentes: keep_alive em toda chamada e aquecimento do worker antes da 1ª tarefa."""
from pydantic import BaseModel

from worker import main as worker_main
from worker.evidencia.agentes.llm import ClienteOllama


class Resposta(BaseModel):
    ok: bool


class ClienteGravador(ClienteOllama):
    def __init__(self, **kw):
        super().__init__(modelo="qwen3:8b", host="http://ollama-falso", **kw)
        self.corpos: list[dict] = []

    def _chamar_bruto(self, corpo):
        self.corpos.append(corpo)
        return {"message": {"content": '{"ok": true}'}}


def test_toda_chamada_pede_para_manter_o_modelo_carregado(monkeypatch):
    monkeypatch.delenv("LLM_KEEP_ALIVE", raising=False)
    llm = ClienteGravador()
    assert llm.gerar("sistema", "usuario", Resposta).ok
    assert llm.corpos[0]["keep_alive"] == "1h"


def test_keep_alive_configuravel(monkeypatch):
    monkeypatch.setenv("LLM_KEEP_ALIVE", "-1")
    llm = ClienteGravador()
    llm.gerar("sistema", "usuario", Resposta)
    assert llm.corpos[0]["keep_alive"] == "-1"


def test_aquecer_carrega_sem_gerar():
    llm = ClienteGravador()
    llm.aquecer()
    corpo = llm.corpos[0]
    assert corpo["messages"] == [] and corpo["keep_alive"] == "1h"
    assert corpo["options"]["num_ctx"] == llm.opcoes["num_ctx"]  # o mesmo contexto das perguntas: não recarrega


class _Agente:
    def __init__(self, llm):
        self.llm = llm


class _Orq:
    def __init__(self, llm):
        self.agentes = {"analise": _Agente(llm)}


def test_worker_aquece_a_llm_do_sistema():
    llm = ClienteGravador()
    assert worker_main.aquecer(lambda: _Orq(llm)) is True
    assert llm.corpos and llm.corpos[0]["messages"] == []


def test_falha_no_aquecimento_nao_derruba_o_worker():
    def quebra():
        raise ConnectionError("Ollama fechado")

    assert worker_main.aquecer(quebra) is False


def test_limite_de_saida_por_tipo_de_resposta(monkeypatch):
    from worker.evidencia.agentes import llm as modulo

    monkeypatch.setattr(modulo, "LIMITES_SAIDA", {"Resposta": 200})
    llm = ClienteGravador()
    llm.gerar("sistema", "usuario", Resposta)
    assert llm.corpos[0]["options"]["num_predict"] == 200
    assert llm.opcoes["num_predict"] == 1500  # o padrão do cliente não muda


def test_sem_limite_proprio_vale_o_geral(monkeypatch):
    from worker.evidencia.agentes import llm as modulo

    monkeypatch.setattr(modulo, "LIMITES_SAIDA", {})
    llm = ClienteGravador()
    llm.gerar("sistema", "usuario", Resposta)
    assert llm.corpos[0]["options"]["num_predict"] == 1500
