"""Pergunta sobre o documento enviado não é recusada como consulta ao processo (passo 3 da demo)."""
from contratos import TrechoEvidencia
from contratos.agentes import DocumentoAnalisado, EstadoTarefa
from worker.evidencia.agentes.triagem import AgenteTriagem

PERGUNTA = "O que o juiz decidiu sobre a multa do artigo 477?"


def _estado(pergunta, com_documento):
    doc = None
    if com_documento:
        trecho = TrechoEvidencia(id="doc:1", indice="trechos_usuario", tipo_fonte="documento_usuario",
                                 texto="Defiro a multa do art. 477 da CLT.", fonte="seu documento — dispositivo",
                                 versao="documento", nota_reranker=0.0)
        doc = DocumentoAnalisado.model_construct(trechos=[trecho])
    return EstadoTarefa(tarefa_id="t", pergunta=pergunta).model_copy(update={"documento": doc})


def test_sem_documento_continua_consulta_individual():
    e = _estado(PERGUNTA, com_documento=False)
    AgenteTriagem().executar(e)
    assert e.triagem.acao == "consulta_individual"


def test_com_documento_segue_para_a_pesquisa():
    e = _estado(PERGUNTA, com_documento=True)
    AgenteTriagem().executar(e)
    assert e.triagem.acao == "responder" and "pergunta_sobre_documento_enviado" in e.triagem.sinais


def test_com_documento_pedido_de_conselho_nao_muda():
    e = _estado("Devo recorrer da sentença?", com_documento=True)
    AgenteTriagem().executar(e)
    assert e.triagem.acao == "orientar_sem_aconselhar"  # explica a regra, sem dizer o que fazer; não muda com documento
