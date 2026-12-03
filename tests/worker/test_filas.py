import fakeredis

from contratos import Status
from worker.filas import ORDEM_PRIORIDADE, PERGUNTAS, canal_tarefa
from worker.main import filas
from worker.publicacao import publicar


def test_perguntas_tem_prioridade():
    assert ORDEM_PRIORIDADE[0] == PERGUNTAS
    assert [q.name for q in filas(fakeredis.FakeRedis())] == list(ORDEM_PRIORIDADE)


def test_publicar_grava_antes_de_publicar():
    r = fakeredis.FakeRedis()
    ps = r.pubsub()
    ps.subscribe(canal_tarefa("t1"))
    ps.get_message()
    gravados = []
    publicar(r, "t1", Status(etapa="lendo"), gravar=lambda t, seq, e, fila: gravados.append((t, seq, e, fila)))
    msg = ps.get_message(timeout=1)
    assert gravados == [("t1", 1, Status(etapa="lendo"), "documentos")]
    assert b'"seq":1' in msg["data"] and b'"etapa":"lendo"' in msg["data"]
