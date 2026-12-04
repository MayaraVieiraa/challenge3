"""Regressões de 03/12: julgado de outro processo narrado como o caso da pessoa e regra de uma categoria
(empresa jornalística, ferroviário) aplicada a qualquer empresa."""
from contratos import TrechoEvidencia
from contratos.agentes import DocumentoAnalisado
from worker.evidencia.agentes.analise import limpar
from worker.evidencia.categorias import aplicavel

from .fakes import T477, BuscadorFalso, sistema


def trecho(ident, tipo, fonte, texto="O empregador paga as verbas rescisórias em até dez dias."):
    indice = "trechos_usuario" if tipo == "documento_usuario" else "corpus_juridico"
    return TrechoEvidencia(id=ident, indice=indice, tipo_fonte=tipo, fonte=fonte, texto=texto, versao="t",
                           nota_reranker=0.9)


JORNAL = trecho("lei:316", "lei", "CLT, Art. 316")
EMENTA = trecho("jur:1", "ementa", "TRT10 · outro processo")
DOC = trecho("doc:1", "documento_usuario", "Seu documento (dispositivo, p. 1)",
             "Conheço do recurso do reclamante e nego-lhe provimento.")


def documento():
    return DocumentoAnalisado(modalidade="pdf", origem="nativo", paginas=1, qualidade_leitura=1, legivel=True,
                              trechos=[DOC])


def test_regra_de_categoria_so_vale_quando_o_contexto_pede():
    assert not aplicavel(JORNAL, "A empresa atrasou meu salário")
    assert aplicavel(JORNAL, "Sou jornalista e o salário atrasou")
    assert aplicavel(JORNAL, "O que diz o art. 316 da CLT?")
    assert not aplicavel(trecho("lei:241", "lei", "CLT, Art. 241"), "Como são pagas as horas extras?")
    assert not aplicavel(trecho("lei:d", "lei", "LC 150/2015 (doméstico), Art. 2º"), "horas extras")
    assert aplicavel(T477, "qualquer pergunta")


def test_pesquisa_troca_regra_de_categoria_pela_geral():
    busca = BuscadorFalso([[JORNAL], [JORNAL, T477]])
    orq, _, _ = sistema([[dict(texto="O empregador paga as verbas rescisórias em até dez dias.", trecho="T1")]],
                        buscador=busca)
    estado = orq.responder("Em quanto tempo a empresa paga as verbas rescisórias?")
    assert [t.id for t in estado.evidencias.trechos] == ["lei:477"]


def test_pergunta_sobre_o_documento_nao_traz_outros_processos():
    busca = BuscadorFalso([])
    orq, _, _ = sistema([[dict(texto="O recurso do reclamante não teve provimento.", trecho="T1")]], buscador=busca)
    estado = orq.responder("O que aconteceu com o recurso do reclamante?", documento=documento())
    assert busca.consultas == [] and [t.id for t in estado.evidencias.trechos] == ["doc:1"]


def test_com_documento_a_pergunta_geral_dispensa_ementas():
    busca = BuscadorFalso([[T477, EMENTA]])
    orq, _, _ = sistema([[dict(texto="O empregador paga as verbas rescisórias em até dez dias.", trecho="T1")]],
                        buscador=busca)
    estado = orq.responder("Em quanto tempo a empresa paga as verbas rescisórias?", documento=documento())
    assert "jur:1" not in [t.id for t in estado.evidencias.trechos]


def test_frase_apoiada_em_ementa_diz_que_e_outro_processo():
    orq, _, _ = sistema([[dict(texto="O empregador paga as verbas rescisórias em até dez dias.", trecho="T1")]],
                        buscador=BuscadorFalso([[EMENTA]]))
    estado = orq.responder("Em quanto tempo a empresa paga as verbas rescisórias?")
    assert estado.resposta.frases[0].texto.startswith("Em outro processo, julgado por um tribunal: ")


def test_rotulo_interno_nao_vaza():
    assert limpar("O trabalhador deve comprovar as horas, conforme o trecho T3.") == (
        "O trabalhador deve comprovar as horas.")
