"""Portão de isolamento (#89, manual): o documento de uma pessoa nunca aparece para outra."""
import fakeredis
import pytest

from contratos import TrechoEvidencia
from contratos.agentes import DocumentoAnalisado
from worker import trechos_usuario

DOC = DocumentoAnalisado(modalidade="pdf", origem="nativo", paginas=1, qualidade_leitura=1.0, legivel=True, trechos=[
    TrechoEvidencia(id="doc:1", indice="trechos_usuario", tipo_fonte="documento_usuario", versao="documento",
                    texto="Julgo improcedente o pedido de horas extras.", fonte="Seu documento (dispositivo, p. 1)",
                    nota_reranker=0.0)])


def test_so_o_dono_le_o_documento():
    r = fakeredis.FakeRedis()
    trechos_usuario.gravar(r, "ana", "t1", DOC)
    assert trechos_usuario.ler(r, "ana", "t1") == DOC
    assert trechos_usuario.ler(r, "rafael", "t1") is None  # mesmo id de documento, outra pessoa
    assert trechos_usuario.ler(r, "ana", "t2") is None


def test_sem_opt_in_some_com_a_sessao(monkeypatch):
    monkeypatch.setenv("SESSAO_MINUTOS", "30")
    r = fakeredis.FakeRedis()
    trechos_usuario.gravar(r, "ana", "t1", DOC)
    assert 0 < r.ttl("trechos_usuario:ana:t1") <= 30 * 60


def test_apagar_meus_dados_remove_so_os_do_usuario():
    r = fakeredis.FakeRedis()
    trechos_usuario.gravar(r, "ana", "t1", DOC)
    trechos_usuario.gravar(r, "ana", "t2", DOC)
    trechos_usuario.gravar(r, "rafael", "t3", DOC)
    assert trechos_usuario.apagar(r, "ana") == 2
    assert trechos_usuario.ler(r, "ana", "t1") is None and trechos_usuario.ler(r, "rafael", "t3") == DOC


def test_exige_usuario():
    r = fakeredis.FakeRedis()
    with pytest.raises(ValueError):
        trechos_usuario.ler(r, "", "t1")
    with pytest.raises(ValueError):
        trechos_usuario.gravar(r, "ana", "", DOC)
