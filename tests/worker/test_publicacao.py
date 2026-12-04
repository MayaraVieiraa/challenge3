"""Gravação em `resultados` e número de sequência por tarefa (#89): o SSE (#87) reenvia do banco o que se perdeu."""
import fakeredis

from contratos import Aviso, Concluido, Status, Versoes
from worker.filas import PERGUNTAS, canal_tarefa
from worker.publicacao import GravadorPostgres, gravador_padrao, ler_mensagem, publicar


def test_seq_cresce_por_tarefa_e_vai_na_mensagem():
    r = fakeredis.FakeRedis()
    ps = r.pubsub()
    ps.subscribe(canal_tarefa("t1"))
    ps.get_message()
    gravados = []

    def gravar(t, seq, e, fila):
        gravados.append((t, seq, e.tipo, fila))

    assert publicar(r, "t1", Status(etapa="lendo"), gravar=gravar) == 1
    assert publicar(r, "t1", Aviso(categoria="incerteza", texto="x"), gravar=gravar, fila=PERGUNTAS) == 2
    assert publicar(r, "t2", Concluido(versoes=Versoes()), gravar=gravar) == 1  # cada tarefa tem a sua sequência
    assert gravados == [("t1", 1, "status", "documentos"), ("t1", 2, "aviso", "perguntas"), ("t2", 1, "concluido",
                                                                                                "documentos")]
    lidas = [ler_mensagem(m["data"]) for m in iter(lambda: ps.get_message(timeout=0.2), None) if m["type"] == "message"]
    assert lidas == [(1, Status(etapa="lendo")), (2, Aviso(categoria="incerteza", texto="x"))]
    assert 0 < r.ttl("seq:t1") <= 2 * 24 * 3600


def test_mensagem_compacta_para_o_backend_reconhecer_o_fim():
    r = fakeredis.FakeRedis()
    ps = r.pubsub()
    ps.subscribe(canal_tarefa("t1"))
    ps.get_message()
    publicar(r, "t1", Concluido(versoes=Versoes()), gravar=lambda *a: None)
    assert b'"tipo":"concluido"' in ps.get_message(timeout=1)["data"]  # backend/main.py procura essa substring


def test_banco_fora_nao_derruba_a_resposta():
    r = fakeredis.FakeRedis()
    gravador = GravadorPostgres("postgresql+psycopg://x:y@127.0.0.1:1/nada")
    assert publicar(r, "t1", Status(etapa="lendo"), gravar=gravador) == 1  # não levanta
    assert gravador._falhou_em is not None
    assert publicar(r, "t1", Status(etapa="buscando"), gravar=gravador) == 2  # e não tenta de novo a cada evento


def test_gravador_padrao_respeita_sem_banco(monkeypatch):
    import worker.publicacao as pub

    monkeypatch.setattr(pub, "_PADRAO", None)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x:y@127.0.0.1:1/nada")
    monkeypatch.setenv("LEXAI_SEM_BANCO", "1")
    assert gravador_padrao() is pub._sem_banco
    monkeypatch.setattr(pub, "_PADRAO", None)
    monkeypatch.delenv("LEXAI_SEM_BANCO")
    assert isinstance(gravador_padrao(), GravadorPostgres)


def test_gravador_novo_tenta_gravar_mesmo_logo_apos_o_boot(monkeypatch):
    """Regressão: com `_falhou_em = 0`, uma máquina ligada há menos de 60 s (runner do CI) não gravava nada."""
    import worker.publicacao as pub

    monkeypatch.setattr(pub.time, "monotonic", lambda: 5.0)
    gravador = GravadorPostgres("postgresql+psycopg://x:y@127.0.0.1:1/nada")
    tentativas = []
    monkeypatch.setattr(gravador, "_conectar", lambda: tentativas.append(1) or (_ for _ in ()).throw(OSError()))
    gravador("t1", 1, Status(etapa="lendo"), "documentos")
    assert tentativas == [1]
