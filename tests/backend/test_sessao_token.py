"""Token que não é uuid é sessão inválida (401), não erro do banco (500)."""
from backend.banco import revogar_sessao, validar_sessao


class _BancoQueQuebraComUuidInvalido:
    def __init__(self):
        self.consultas = 0

    def execute(self, sql, params):
        self.consultas += 1
        raise AssertionError("não devia consultar o banco com token malformado")


def test_token_malformado_nao_vai_ao_banco():
    db = _BancoQueQuebraComUuidInvalido()
    assert validar_sessao(db, "inventado") is None
    revogar_sessao(db, "inventado")
    assert db.consultas == 0
