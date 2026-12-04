"""Cadastro e aceite dos termos com Postgres real; apaga a conta de teste no fim."""
import os
import uuid

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integracao


def test_cadastro_grava_o_aceite_e_a_conta_antiga_precisa_aceitar(monkeypatch):
    if not os.getenv("DATABASE_URL"):
        pytest.skip("DATABASE_URL não definido")
    from backend import banco
    from backend.config import config
    from backend.main import _conectar_db, app

    monkeypatch.setattr(config, "database_url", os.environ["DATABASE_URL"])

    api = TestClient(app)
    cred = {"email": f"teste-{uuid.uuid4().hex}@exemplo.com", "senha": "senha-de-teste-1"}
    assert api.post("/auth/registrar", json=cred).status_code == 400  # sem aceite não há conta
    assert api.post("/auth/registrar", json={**cred, "email": "a@", "versao_termos": banco.VERSAO_TERMOS}).status_code == 400
    r = api.post("/auth/registrar", json={**cred, "versao_termos": banco.VERSAO_TERMOS})
    assert r.status_code == 200
    cabecalho = {"Authorization": f"Bearer {r.json()['access_token']}"}
    try:
        assert api.post("/auth/registrar", json={**cred, "versao_termos": banco.VERSAO_TERMOS}).status_code == 409
        with _conectar_db() as conn:  # simula uma conta criada antes do registro do aceite
            conn.execute("UPDATE contas SET termos_versao = NULL, termos_aceitos_em = NULL WHERE email = %s",
                         (cred["email"],))
        assert api.post("/auth/login", json=cred).json()["termos_pendentes"] is True
        assert api.post("/processos/consultar", json={"numero": "1"}, headers=cabecalho).status_code == 403
        aceite = {"versao_termos": banco.VERSAO_TERMOS}
        assert api.post("/conta/aceitar-termos", json=aceite, headers=cabecalho).status_code == 200
        assert api.post("/auth/login", json=cred).json()["termos_pendentes"] is False
        assert api.post("/processos/consultar", json={"numero": "1"}, headers=cabecalho).status_code == 422
    finally:
        assert api.delete("/conta/meus-dados", headers=cabecalho).status_code == 200
