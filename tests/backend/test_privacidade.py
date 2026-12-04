"""Isolamento entre usuários e "apagar meus dados" no Redis (RNF01)."""
import fakeredis
import pytest

from backend import privacidade
from worker import trechos_usuario
from worker.filas import historico_tarefa


def test_so_o_dono_le_a_tarefa_de_uma_conta():
    assert privacidade.pode_ler(b"conta-a", "conta-a")
    assert not privacidade.pode_ler(b"conta-a", "conta-b")
    assert not privacidade.pode_ler(b"conta-a", "anonimo")
    assert privacidade.pode_ler(b"anonimo", "anonimo") and privacidade.pode_ler(None, "anonimo")


def test_apagar_remove_so_os_dados_da_pessoa(tmp_path):
    from rq import Queue

    r = fakeredis.FakeRedis()
    entrada = tmp_path / "entrada.pdf"
    entrada.write_bytes(b"%PDF")
    Queue("documentos", connection=r).enqueue("worker.pipelines.processar_documento", job_id="t1",
                                              kwargs={"caminho": str(entrada)})
    for conta, tarefa in (("a", "t1"), ("b", "t2")):
        privacidade.registrar_dono(r, tarefa, conta, 60)
        r.rpush(historico_tarefa(tarefa), "{}")
        r.set(f"trechos_usuario:{conta}:{tarefa}", "{}")

    resumo = privacidade.apagar_do_redis(r, "a")

    assert resumo == {"tarefas_removidas": 1, "documentos_removidos": 1}
    assert not entrada.exists() and not r.exists("rq:job:t1", historico_tarefa("t1"), "trechos_usuario:a:t1")
    assert r.exists(historico_tarefa("t2")) and r.exists("trechos_usuario:b:t2")
    assert trechos_usuario.apagar(r, "a") == 0


def test_apagar_exige_conta():
    with pytest.raises(ValueError):
        privacidade.apagar_do_redis(fakeredis.FakeRedis(), "anonimo")
