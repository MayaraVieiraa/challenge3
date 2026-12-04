"""Portão da semana 4 (#28): um PDF entra pela fila e o app recebe, frase a frase, uma explicação com fontes — no CI,
com Redis falso e agentes simulados (sem modelos)."""
import fakeredis
import pytest

from tests.agentes.fakes import sistema
from worker.filas import canal_tarefa
from worker.pipelines import processar_documento
from worker.publicacao import ler_mensagem

pymupdf = pytest.importorskip("pymupdf")

ACORDAO = """PODER JUDICIARIO
IDENTIFICACAO
PROCESSO n. 0000566-05.2024.5.10.0001 - RO
RELATOR(A): Desembargador PEDRO LUIS VICENTIN FOLTRAN
RECORRENTE: M. V. M.
RECORRIDO: C. E. F.
EMENTA
HORAS EXTRAS. CONTROLES DE JORNADA. HORAS EXTRAS DEVIDAS.
DANO MORAL. NAO CONFIGURADO.
Recurso do reclamante conhecido e desprovido.
RELATORIO
Contra a sentenca recorreu o reclamante.
FUNDAMENTACAO
Conheco do recurso.
CONCLUSAO
Conheco do recurso e, no merito, nego-lhe provimento.
ACORDAO
ACORDAM os integrantes da Turma em negar provimento ao recurso."""

BOA = [dict(texto="O empregador paga as verbas rescisórias em até dez dias após o fim do contrato.", trecho="T1")]


def _pdf(tmp_path, texto):
    doc = pymupdf.open()
    pagina = doc.new_page()
    y = 60
    for paragrafo in texto.split("\n"):
        pagina.insert_text((50, y), paragrafo, fontsize=9)
        y += 14
    caminho = tmp_path / "decisao.pdf"
    doc.save(caminho)
    return str(caminho)


def _eventos(redis, tarefa_id, rodar):
    ps = redis.pubsub()
    ps.subscribe(canal_tarefa(tarefa_id))
    ps.get_message()
    rodar()
    saida = []
    while (m := ps.get_message(timeout=0.2)) is not None:
        if m["type"] == "message":
            saida.append(ler_mensagem(m["data"])[1])
    return saida


def test_pdf_pela_fila_vira_frases_com_fonte(tmp_path):
    r = fakeredis.FakeRedis()
    orq, _, _ = sistema([BOA])
    caminho = _pdf(tmp_path, ACORDAO)
    eventos = _eventos(r, "t1", lambda: processar_documento("t1", "u1", caminho, guardar=False, redis=r, orquestrador=orq))
    tipos = [e.tipo for e in eventos]
    assert tipos[0] == "status" and tipos[-1] == "concluido"
    frases = [e for e in eventos if e.tipo == "frase"]
    assert [f.ordem for f in frases] == list(range(len(frases)))  # frase a frase, sem buraco na numeração
    assert all(f.fonte and f.trecho_texto for f in frases)  # cada frase com a fonte e o trecho literal
    textos = " ".join(f.texto for f in frases)
    assert "recurso ordinário" in textos and "desprovido" in textos
    assert any(f.fonte.startswith("seu documento") for f in frases) and any(f.fonte.startswith("CLT") for f in frases)
    assert "M. V. M." not in textos  # nenhum nome de parte nas frases
    assert "classificador_tipo_fase" in eventos[-1].versoes.modelos
    assert not (tmp_path / "decisao.pdf").exists()  # sem opt-in, o original é apagado


def test_pdf_sem_texto_pede_nova_foto(tmp_path):
    r = fakeredis.FakeRedis()
    doc = pymupdf.open()
    doc.new_page()
    caminho = tmp_path / "vazio.pdf"
    doc.save(caminho)
    eventos = _eventos(r, "t2", lambda: processar_documento("t2", "u1", str(caminho), guardar=True, redis=r,
                                                           orquestrador=sistema([])[0]))
    assert any(e.tipo == "aviso" and e.categoria == "nova_foto" for e in eventos)
    assert eventos[-1].tipo == "concluido" and caminho.exists()


def test_pergunta_sobre_o_documento_usa_os_trechos_dele(tmp_path):
    from worker import trechos_usuario
    from worker.pipelines import responder_pergunta

    r = fakeredis.FakeRedis()
    caminho = _pdf(tmp_path, ACORDAO)
    processar_documento("t1", "u1", caminho, guardar=False, redis=r, orquestrador=sistema([BOA])[0])
    doc = trechos_usuario.ler(r, "u1", "t1")
    assert doc is not None and doc.trechos and doc.classificacao is not None
    assert all("M. V. M." not in t.texto for t in doc.trechos)

    resposta = [dict(texto="O documento diz que o recurso do reclamante foi desprovido.", trecho="T1")]
    orq, _, _ = sistema([resposta])
    eventos = _eventos(r, "p1", lambda: responder_pergunta("p1", "u1", "O que aconteceu com o recurso do reclamante?",
                                                          "t1", redis=r, orquestrador=orq))
    frases = [e for e in eventos if e.tipo == "frase"]
    assert frases and frases[0].fonte.startswith("Seu documento")
    assert "recurso" in frases[0].trecho_texto.lower()
    assert eventos[-1].tipo == "concluido"


def test_pergunta_sobre_documento_de_outra_pessoa_nao_ve_o_documento(tmp_path):
    from worker.pipelines import responder_pergunta

    r = fakeredis.FakeRedis()
    processar_documento("t1", "u1", _pdf(tmp_path, ACORDAO), guardar=False, redis=r, orquestrador=sistema([BOA])[0])
    orq, _, _ = sistema([BOA])
    eventos = _eventos(r, "p2", lambda: responder_pergunta("p2", "u2", "O que aconteceu com o recurso?", "t1",
                                                          redis=r, orquestrador=orq))
    assert eventos[0].tipo == "aviso" and "Não encontrei mais o documento" in eventos[0].texto
    assert all(not e.fonte.startswith("Seu documento") for e in eventos if e.tipo == "frase")


SENTENCA = """PODER JUDICIARIO
JUSTICA DO TRABALHO
1a VARA DO TRABALHO DE BRASILIA - DF
PROCESSO: 0000123-45.2025.5.10.0001
RECLAMANTE: MARIA APARECIDA DOS SANTOS
RECLAMADO: COMERCIAL EXEMPLO LTDA
SENTENCA
I - RELATORIO
A reclamante pede verbas rescisorias e indenizacao por dano moral.
II - FUNDAMENTACAO
Nao comprovado o pagamento das verbas rescisorias no prazo do art. 477 da CLT.
III - DISPOSITIVO
ANTE O EXPOSTO, julgo PARCIALMENTE PROCEDENTES os pedidos para condenar a reclamada ao pagamento
de: a) saldo de salario; b) multa de 40% do FGTS. Julgo improcedente o pedido de indenizacao por dano moral."""


def test_sentenca_de_primeiro_grau_tem_resultado_por_pedido_e_proximos_passos(tmp_path):
    r = fakeredis.FakeRedis()
    eventos = _eventos(r, "s1", lambda: processar_documento("s1", "u1", _pdf(tmp_path, SENTENCA), guardar=False,
                                                           redis=r, orquestrador=sistema([BOA])[0]))
    textos = [e.texto for e in eventos if e.tipo == "frase"]
    assert any("sentença de primeiro grau" in t for t in textos)
    assert any("parcialmente procedentes" in t for t in textos)
    assert any("FGTS" in t and "foi reconhecido" in t for t in textos)
    assert any("dano moral" in t and "não foi reconhecido" in t for t in textos)
    assert any(e.tipo == "frase" and e.fonte == "CLT, Art. 895" for e in eventos)
    assert any(e.tipo == "aviso" and e.categoria == "encaminhamento" for e in eventos)
    assert "MARIA" not in " ".join(textos)
    assert "catalogo" in eventos[-1].versoes.indices


def test_falha_na_pergunta_vira_evento_de_erro():
    class Quebrado:
        def responder(self, *a, **kw):
            raise RuntimeError("LLM fora")

    from worker.pipelines import responder_pergunta

    r = fakeredis.FakeRedis()

    def rodar():
        with pytest.raises(RuntimeError):
            responder_pergunta("p9", "u1", "O que é FGTS?", None, redis=r, orquestrador=Quebrado())

    assert _eventos(r, "p9", rodar)[-1].tipo == "erro"


def test_worker_no_macos_nao_faz_fork():
    from rq import SimpleWorker, Worker

    from worker.main import classe_worker

    assert classe_worker("darwin") is SimpleWorker and classe_worker("linux") is Worker

class _OrquestradorQuebrado:
    publicar = None

    def responder(self, *_a, **_k):
        raise ConnectionError("Ollama fora")

    def explicar(self, *_a, **_k):
        raise ConnectionError("Ollama fora")


def _eventos_com_falha(redis, tarefa_id, rodar):
    """Como `_eventos`, mas a função deve levantar (o RQ precisa ver a falha para tentar de novo)."""
    ps = redis.pubsub()
    ps.subscribe(canal_tarefa(tarefa_id))
    ps.get_message()
    with pytest.raises(ConnectionError):
        rodar()
    saida = []
    while (m := ps.get_message(timeout=0.2)) is not None:
        if m["type"] == "message":
            saida.append(ler_mensagem(m["data"])[1])
    return saida


def test_pergunta_que_falha_na_ultima_tentativa_publica_erro():
    from worker.pipelines import responder_pergunta

    r = fakeredis.FakeRedis()
    eventos = _eventos_com_falha(r, "p3", lambda: responder_pergunta("p3", "u1", "O que é aviso prévio?", None,
                                                                    redis=r, orquestrador=_OrquestradorQuebrado()))
    assert [e.tipo for e in eventos] == ["erro"]  # sem ele o app esperaria a resposta para sempre


def test_falha_antes_da_ultima_tentativa_nao_fecha_o_app_e_mantem_o_arquivo(tmp_path, monkeypatch):
    import os

    import worker.pipelines as p
    from worker.pipelines import responder_pergunta

    monkeypatch.setattr(p, "ultima_tentativa", lambda: False)
    r = fakeredis.FakeRedis()
    eventos = _eventos_com_falha(r, "p4", lambda: responder_pergunta("p4", "u1", "O que é aviso prévio?", None,
                                                                    redis=r, orquestrador=_OrquestradorQuebrado()))
    assert all(e.tipo != "erro" for e in eventos)

    caminho = _pdf(tmp_path, ACORDAO)
    eventos = _eventos_com_falha(r, "t9", lambda: processar_documento("t9", "u1", caminho, guardar=False, redis=r,
                                                                      orquestrador=_OrquestradorQuebrado()))
    assert all(e.tipo != "erro" for e in eventos)
    assert os.path.exists(caminho)  # fica para a nova tentativa do RQ
