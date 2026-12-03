"""Ingestão do índice único corpus_juridico (decisão 0001): sem banco, só a lógica; o ciclo com Postgres real está
em tests/integracao/test_corpus_juridico.py."""
import fakeredis
import numpy as np
import pytest

from contratos import Aviso, Concluido, Erro, Status
from tests.worker.test_fluxo_documento import _eventos
from worker.ingestao.corpus_juridico import Lote, Regressao, linhas, promover, resumo
from worker.pipelines import ingerir_lote

DOCS = [dict(id="lei:abc", tipo_fonte="lei", fonte="CLT, Art. 477", texto="O pagamento...", origem="http://planalto"),
        dict(id="jur:tst-sum-425", tipo_fonte="sumula", fonte="Súmula 425 do TST", texto="O jus postulandi...",
             versao="recorte-demo"),
        dict(id="jur:x", tipo_fonte="acordao", fonte="TRT-10", texto="Ementa...", versao="recorte-demo")]


def test_linhas_levam_a_citacao_como_referencia_e_tipo_desconhecido_vira_ementa():
    lote = Lote(versao="2026-12-03-abc", docs=DOCS, vetores=np.zeros((3, 4), dtype="float32"))
    lei, sumula, outro = linhas(lote)
    assert lei[:6] == ("lei:abc", "2026-12-03-abc", "lei", "http://planalto", "CLT, Art. 477", "O pagamento...")
    assert sumula[2:5] == ("sumula", "recorte-demo", "Súmula 425 do TST")
    assert outro[2] == "ementa"


def test_vetores_e_trechos_precisam_bater():
    with pytest.raises(ValueError):
        linhas(Lote(versao="v", docs=DOCS, vetores=np.zeros((2, 4), dtype="float32")))


@pytest.mark.parametrize("candidata, em_uso, tipos, aprovada", [
    (0.8, None, {"lei": 10, "sumula": 5}, True),     # primeira versão: só precisa trazer lei e jurisprudência
    (0.8, 0.8, {"lei": 10, "ementa": 5}, True),      # empate não reprova
    (0.7, 0.8, {"lei": 10, "sumula": 5}, False),     # perdeu fonte esperada
    (0.9, None, {"lei": 10}, False),                 # sem jurisprudência
])
def test_regressao_nao_aceita_perder_fonte_nem_tipo(candidata, em_uso, tipos, aprovada):
    r = Regressao(versao="v", recall_candidata=candidata, recall_em_uso=em_uso, por_tipo=tipos)
    assert r.aprovada is aprovada
    assert ("APROVADA" if aprovada else "REPROVADA") in resumo(r)


def test_promover_exige_quem_aprovou():
    with pytest.raises(ValueError, match="Curadoria"):
        promover(conexao=None, versao="v", aprovado_por="  ")


def test_fila_de_ingestao_publica_progresso_e_para_na_candidata():
    r = fakeredis.FakeRedis()

    def ingerir(lote, device=None, ao_avancar=None):
        for etapa in ("lendo", "escrevendo", "verificando"):
            ao_avancar(etapa)
        return Regressao(versao="2026-12-03-abc", recall_candidata=0.9, recall_em_uso=None,
                         por_tipo={"lei": 1, "sumula": 1})

    eventos = _eventos(r, "t-ing", lambda: ingerir_lote("t-ing", "recorte-demo", redis=r, ingerir=ingerir))
    assert [e.etapa for e in eventos if isinstance(e, Status)] == ["lendo", "escrevendo", "verificando"]
    aviso = next(e for e in eventos if isinstance(e, Aviso))
    assert "candidata até a Curadoria aprovar" in aviso.texto
    assert eventos[-1] == Concluido(versoes={"indices": {"corpus_juridico": "2026-12-03-abc;candidata;regressao=ok"}})


def test_falha_na_ingestao_publica_erro_e_nao_muda_a_versao_em_uso():
    r = fakeredis.FakeRedis()

    def quebra(lote, device=None, ao_avancar=None):
        raise OSError("disco cheio")

    def rodar():
        with pytest.raises(OSError):  # relança: o RQ marca a tarefa como falha
            ingerir_lote("t-err", "recorte-demo", redis=r, ingerir=quebra)

    eventos = _eventos(r, "t-err", rodar)
    assert isinstance(eventos[-1], Erro) and "a versão em uso não mudou" in eventos[-1].o_que_fazer
