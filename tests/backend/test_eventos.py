"""SSE: quem conecta depois (ou reconecta) recebe o que já saiu; tarefa que morreu calada vira evento de erro."""
import fakeredis
from fastapi.testclient import TestClient

import backend.main
from contratos import Concluido, Status, Versoes
from worker.publicacao import publicar

cliente = TestClient(backend.main.app)


def _redis(monkeypatch):
    servidor = fakeredis.FakeServer()
    monkeypatch.setattr(backend.main.AsyncRedis, "from_url", lambda _url: fakeredis.FakeAsyncRedis(server=servidor))
    return fakeredis.FakeRedis(server=servidor)


def _publicar(r, tarefa_id):
    for evento in (Status(etapa="lendo"), Concluido(versoes=Versoes())):
        publicar(r, tarefa_id, evento, gravar=lambda *a: None)


def test_conexao_atrasada_recebe_o_historico(monkeypatch):
    r = _redis(monkeypatch)
    _publicar(r, "h1")
    corpo = cliente.get("/tarefas/h1/eventos").text
    assert "id: 1\n" in corpo and '"tipo":"status"' in corpo and '"tipo":"concluido"' in corpo
    assert 0 < r.ttl("eventos:h1") <= 3600


def test_reconexao_recebe_so_o_que_faltou(monkeypatch):
    _publicar(_redis(monkeypatch), "h2")
    corpo = cliente.get("/tarefas/h2/eventos", headers={"Last-Event-ID": "1"}).text
    assert '"tipo":"status"' not in corpo and '"tipo":"concluido"' in corpo


def test_tarefa_que_falhou_sem_publicar_vira_erro(monkeypatch):
    _redis(monkeypatch).hset("rq:job:h3", "status", "failed")
    assert '"tipo":"erro"' in cliente.get("/tarefas/h3/eventos").text
