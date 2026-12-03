"""Os dois agentes com MCP em memória, DataJud simulado e LLM falsa."""
import anyio
import pytest

pytest.importorskip("mcp", reason="instale mcp_lexai/requirements.txt")
from comum.datajud import Processo  # noqa: E402
from mcp_lexai.agentes import AgenteConsulta, AgenteExplicador, FalhaNaConsulta  # noqa: E402
from mcp_lexai.agentes.__main__ import EXEMPLO  # noqa: E402
from mcp_lexai.agentes.explicador import do_glossario  # noqa: E402
from mcp_lexai.servidor import servidor  # noqa: E402

from .test_datajud import numero, simular  # noqa: E402

DESCONHECIDO = "Movimento Inventado"


class LLMFalsa:
    modelo = "falso"

    def __init__(self, explicacao):
        self.explicacao, self.pedidos = explicacao, []

    def gerar(self, sistema, usuario, formato):
        self.pedidos.append(usuario)
        return formato.model_validate({"itens": [{"movimento": DESCONHECIDO, "explicacao": self.explicacao}]})


def exemplo():
    processo = Processo.model_validate_json(EXEMPLO.read_text(encoding="utf-8"))
    processo.instancias[0].movimentos[3].nome = DESCONHECIDO
    return processo


def test_consulta_busca_pelo_mcp_e_explicador_traduz(monkeypatch):
    n = numero()
    simular(monkeypatch, [{"numeroProcesso": n, "grau": "G1", "movimentos": [{"nome": "Distribuição"}]}])
    processo = anyio.run(AgenteConsulta(servidor).consultar, n)
    passo = AgenteExplicador().explicar(processo).etapas[0].passos[0]
    assert passo.origem == "glossario" and "registrado" in passo.explicacao


def test_falha_da_ferramenta_chega_ao_chamador():
    with pytest.raises(FalhaNaConsulta, match="20 dígitos"):
        anyio.run(AgenteConsulta(servidor).consultar, "123")


def test_llm_so_recebe_o_nome_do_movimento_desconhecido():
    llm = LLMFalsa("O juiz pediu mais informações antes de decidir.")
    r = AgenteExplicador(llm).explicar(exemplo())
    assert llm.pedidos == [f"MOVIMENTOS:\n- {DESCONHECIDO}"]
    assert [p.origem for p in r.etapas[0].passos] == ["glossario", "glossario", "glossario", "ia", "glossario"]
    assert any("sem fonte" in a for a in r.avisos) and "[IA]" in r.texto()


@pytest.mark.parametrize("ruim", ["Você deve recorrer agora.", "O prazo é de 8 dias.", "Você vai ganhar a causa.", ""])
def test_conselho_prazo_e_promessa_sao_descartados(ruim):
    r = AgenteExplicador(LLMFalsa(ruim)).explicar(exemplo())
    assert r.etapas[0].passos[3].origem == "sem_explicacao"


def test_llm_fora_do_ar_nao_perde_os_fatos():
    class Fora:
        def gerar(self, *a):
            raise OSError("fora")

    r = AgenteExplicador(Fora()).explicar(exemplo())
    assert len(r.etapas[0].passos) == 5 and any("não respondeu" in a for a in r.avisos)


def test_glossario_prefere_o_termo_mais_especifico():
    assert "não aceitou" in do_glossario("Improcedência")
    assert "parte" in do_glossario("Procedência em Parte")


def test_sem_llm_o_desconhecido_fica_sem_explicacao_e_o_exemplo_usa_o_glossario():
    assert AgenteExplicador().explicar(exemplo()).etapas[0].passos[3].origem == "sem_explicacao"
    original = Processo.model_validate_json(EXEMPLO.read_text(encoding="utf-8"))
    assert {p.origem for p in AgenteExplicador().explicar(original).etapas[0].passos} == {"glossario"}
