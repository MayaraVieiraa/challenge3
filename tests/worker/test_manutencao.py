from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from worker.manutencao import limpar, vencidos

AGORA = datetime(2026, 11, 27, 12, tzinfo=UTC)


def obj(nome, horas):
    return SimpleNamespace(object_name=nome, last_modified=AGORA - timedelta(hours=horas))


class S3Falso:
    def __init__(self, buckets):
        self.buckets, self.apagados = buckets, []

    def bucket_exists(self, b):
        return b in self.buckets

    def list_objects(self, b, recursive=True):
        return self.buckets[b]

    def remove_object(self, b, nome):
        self.apagados.append((b, nome))


def test_vencidos():
    assert vencidos([obj("a", 30), obj("b", 2)], AGORA, timedelta(hours=24)) == ["a"]


def test_limpa_entrada_e_prazo_de_guarda(monkeypatch):
    monkeypatch.setenv("PRAZO_GUARDA_DIAS", "30")
    s3 = S3Falso({"entrada": [obj("e1", 25), obj("e2", 1)], "originais": [obj("o1", 24 * 31), obj("o2", 24 * 5)]})
    assert limpar(s3, agora=AGORA) == {"entrada": 1, "originais": 1}
    assert s3.apagados == [("entrada", "e1"), ("originais", "o1")]


def test_simular_nao_apaga():
    s3 = S3Falso({"entrada": [obj("e1", 48)]})
    assert limpar(s3, simular=True, agora=AGORA)["entrada"] == 1 and s3.apagados == []


class _Cursor:
    def __init__(self, n):
        self.rowcount, self._n = n, n

    def fetchone(self):
        return (self._n,)


class BancoFalso:
    def __init__(self, linhas=3):
        self.sql, self.linhas = [], linhas

    def execute(self, sql, params=()):
        self.sql.append((sql, params))
        return _Cursor(self.linhas)


def test_limpa_banco_so_o_que_tem_prazo():
    from worker.manutencao import limpar_banco

    db = BancoFalso()
    out = limpar_banco(db, agora=AGORA, originais_apagados=["u/t1.pdf"])
    assert out == {"trechos_usuario": 3, "sessoes": 3, "tarefas_sem_original": 3}
    comandos = [s for s, _ in db.sql]
    assert comandos[0].startswith("DELETE FROM trechos_usuario WHERE expira_em IS NOT NULL")
    assert comandos[1].startswith("DELETE FROM sessoes")
    assert comandos[2].startswith("UPDATE tarefas SET original_chave = NULL")
    assert db.sql[2][1] == (["u/t1.pdf"],)
    assert not any("resultados" in s or "DELETE FROM tarefas" in s for s in comandos)  # sem prazo próprio


def test_limpar_banco_simulado_so_conta():
    from worker.manutencao import limpar_banco

    db = BancoFalso(linhas=2)
    out = limpar_banco(db, simular=True, agora=AGORA, originais_apagados=["x"])
    assert out == {"trechos_usuario": 2, "sessoes": 2, "tarefas_sem_original": 0}
    assert all(s.startswith("SELECT count(*)") for s, _ in db.sql)


def test_limpar_informa_os_originais_apagados(monkeypatch):
    monkeypatch.setenv("PRAZO_GUARDA_DIAS", "30")
    s3 = S3Falso({"entrada": [obj("e1", 25)], "originais": [obj("o1", 24 * 31), obj("o2", 24)]})
    originais = []
    limpar(s3, agora=AGORA, originais_apagados=originais)
    assert originais == ["o1"]
