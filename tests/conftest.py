import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _previsoes_em_pasta_temporaria(tmp_path, monkeypatch):
    """O log de previsões (worker/modelos/monitoramento.py) nunca escreve em dados/ durante os testes."""
    monkeypatch.setenv("LEXAI_PREVISOES_DIR", str(tmp_path / "previsoes"))


@pytest.fixture(autouse=True)
def _backend_sem_servicos_locais(monkeypatch):
    """Testes não leem o banco nem o armazenamento do `.env` de quem os roda; quem precisa deles configura o seu."""
    try:
        from backend.config import config
    except ImportError:
        return
    monkeypatch.setattr(config, "database_url", "")
    monkeypatch.setattr(config, "minio_endpoint", "")
