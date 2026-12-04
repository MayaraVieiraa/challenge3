"""Catálogo de fases (RF05) e checklists (RF08), #90: toda frase tem fonte que existe e passa nas guardas de saída."""
import pytest

from contratos import Classificacao, ResultadoPedido
from worker.evidencia import catalogo
from worker.evidencia.agentes.validacao import motivo_por_regra


def _todos():
    fases, checklists = catalogo.carregar()
    for tipo, dados in fases["tipos"].items():
        for p in dados["passos"]:
            yield f"fase:{tipo}", p["texto"], p["fonte"]
    for item in checklists["pedidos"]:
        yield f"checklist:{item['id']}", item["texto"], item["fonte"]


@pytest.mark.parametrize("onde,texto,fonte", list(_todos()), ids=lambda v: v if isinstance(v, str) and ":" in v else "")
def test_toda_frase_tem_fonte_na_base_e_passa_nas_guardas(onde, texto, fonte):
    literal = catalogo.resolver(fonte)  # KeyError = artigo ou súmula que não existe na base
    assert literal.texto
    assert motivo_por_regra(texto, literal.texto, limiar_lexical=0) is None, onde
    assert "você deve" not in texto.lower() and "até o dia" not in texto.lower()  # prazo é regra, não data


def _cls(tipo, pedidos=(), abstencao=False):
    return Classificacao(tarefa_id="t", tipo_documento=tipo, confianca_tipo=0.9, fase=None, confianca_fase=0.0,
                         pedidos=[ResultadoPedido(pedido=p, resultado="procedente", confianca=0.6) for p in pedidos],
                         abstencao=abstencao)


def test_sentenca_traz_recurso_ordinario_e_sumula_425():
    fontes = [f.fonte for f in catalogo.frases(_cls("sentenca"))]
    assert "CLT, Art. 895" in fontes and "Súmula 425 do TST" in fontes


def test_checklist_pelos_pedidos_sem_repetir():
    frases = catalogo.frases(_cls("sentenca", ["horas extras", "intervalo intrajornada suprimido"]), inicio=5)
    textos = [f.texto for f in frases]
    assert len(textos) == len(set(textos))
    assert any(f.fonte == "CLT, Art. 74" for f in frases) and any(f.fonte == "Súmula 338 do TST" for f in frases)
    assert [f.ordem for f in frases] == list(range(5, 5 + len(frases)))
    assert all(f.trecho_texto for f in frases)  # o artigo literal vai ao lado da frase


def test_sem_tipo_ou_com_abstencao_nao_inventa_proximos_passos():
    assert catalogo.frases(_cls(None)) == []
    assert catalogo.frases(_cls("sentenca", abstencao=True)) == []


def test_versao_marca_revisao_pendente():
    assert catalogo.aprovado() is False and catalogo.versao().endswith("em-revisao")
