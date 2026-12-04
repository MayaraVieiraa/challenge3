"""Painel de monitoramento (#40): tempos por fila, falhas e memória, só a partir do Redis."""
import fakeredis

from contratos import Concluido, Frase, Status, Versoes
from worker import metricas
from worker.filas import DOCUMENTOS, PERGUNTAS
from worker.metricas import chave_serie, registrar_evento
from worker.painel import _percentis, coletar, texto
from worker.publicacao import publicar
from worker.saude import chave


def test_latencia_da_primeira_frase_e_duracao():
    r = fakeredis.FakeRedis()
    registrar_evento(r, "t1", 1, "status", PERGUNTAS, agora=100.0)
    registrar_evento(r, "t1", 2, "frase", PERGUNTAS, agora=112.5)
    registrar_evento(r, "t1", 3, "frase", PERGUNTAS, agora=130.0)  # só a primeira conta
    registrar_evento(r, "t1", 4, "concluido", PERGUNTAS, agora=140.0)
    assert [float(x) for x in r.lrange(chave_serie(PERGUNTAS, "primeira_frase_s"), 0, -1)] == [12.5]
    assert [float(x) for x in r.lrange(chave_serie(PERGUNTAS, "duracao_s"), 0, -1)] == [40.0]
    assert not r.exists("lexai:metricas:tarefa:t1")  # estado da tarefa some ao terminar


def test_erro_conta_falha_do_dia_e_nao_conta_duracao():
    r = fakeredis.FakeRedis()
    registrar_evento(r, "t2", 1, "status", DOCUMENTOS, agora=0.0)
    registrar_evento(r, "t2", 2, "erro", DOCUMENTOS, agora=5.0)
    assert int(r.get(metricas.chave_falhas(DOCUMENTOS))) == 1
    assert r.llen(chave_serie(DOCUMENTOS, "duracao_s")) == 0


def test_metrica_nunca_derruba_a_tarefa():
    class Quebrado:
        def __getattr__(self, _):
            raise ConnectionError("redis fora")

    registrar_evento(Quebrado(), "t3", 1, "status", DOCUMENTOS)  # não levanta


def test_publicar_alimenta_o_painel():
    r = fakeredis.FakeRedis()
    nada = lambda *a: None  # noqa: E731
    publicar(r, "t4", Status(etapa="lendo"), gravar=nada)
    frase = Frase(ordem=0, texto="O pedido foi aceito.", trecho_id="d:1", trecho_texto="julgo procedente", fonte="documento")
    publicar(r, "t4", frase, gravar=nada)
    publicar(r, "t4", Concluido(versoes=Versoes()), gravar=nada)
    assert r.llen(chave_serie(DOCUMENTOS, "primeira_frase_s")) == 1
    assert r.llen(chave_serie(DOCUMENTOS, "duracao_s")) == 1


def test_janela_limita_a_lista():
    r = fakeredis.FakeRedis()
    for i in range(metricas.JANELA + 20):
        registrar_evento(r, f"x{i}", 1, "status", PERGUNTAS, agora=0.0)
        registrar_evento(r, f"x{i}", 2, "concluido", PERGUNTAS, agora=1.0)
    assert r.llen(chave_serie(PERGUNTAS, "duracao_s")) == metricas.JANELA


def test_percentis():
    assert _percentis([]) == {"n": 0, "p50": None, "p95": None}
    p = _percentis([float(x) for x in range(1, 101)])
    assert p["n"] == 100 and p["p50"] == 50.5 and p["p95"] == 95.0


def test_coletar_e_texto():
    r = fakeredis.FakeRedis()
    r.set(chave(), 6144.0, ex=90)
    registrar_evento(r, "t5", 1, "status", PERGUNTAS, agora=0.0)
    registrar_evento(r, "t5", 2, "frase", PERGUNTAS, agora=20.0)
    d = coletar(r)
    assert d["workers"][0]["memoria_mb"] == 6144.0
    assert d["filas"][PERGUNTAS]["primeira_frase_s"]["p50"] == 20.0
    assert d["filas"][DOCUMENTOS]["esperando"] == 0
    saida = texto(d)
    assert "6.0 GB de pico" in saida and "até a 1ª frase 20.0 / 20.0 s (1)" in saida


def test_sem_worker_vivo():
    assert "nenhum vivo" in texto(coletar(fakeredis.FakeRedis()))


def test_memoria_mb_positiva():
    assert metricas.memoria_mb() > 1
