"""Carregamento dos modelos "em uso" no MLflow (Eng. de ML e MLOps).

Estágios: candidato -> aprovado -> em uso. Só Eng. de ML + Curadoria promovem para "em uso" (alias `em-uso`).
"""
from __future__ import annotations

import os
from typing import Any

MODELOS = (
    "classificador_tipo_fase",
    "extrator_campos",
    "resultado_pedido",
    "intencao_guarda",
    "reranker",
    "verificador_nli",
)


def carregar_em_uso(
    *,
    tracking_uri: str | None = None,
    cliente_mlflow: Any = None,
    carregar_pyfunc: Any = None,
) -> dict[str, dict[str, Any]]:
    """Busca no MLflow a versão com alias `em-uso` de cada modelo em `MODELOS`.

    Quando `MLFLOW_TRACKING_URI` não está configurado ou o modelo ainda não foi promovido, registra estado
    `'ausente'` sem travar a inicialização de componentes que possuem fallback determinístico.
    """
    uri = (tracking_uri if tracking_uri is not None else os.getenv("MLFLOW_TRACKING_URI", "")).strip()
    if not uri and cliente_mlflow is None:
        return {nome: {"status": "sem_mlflow", "versao": None, "modelo": None} for nome in MODELOS}

    if cliente_mlflow is None or carregar_pyfunc is None:
        try:
            import mlflow
            from mlflow.tracking import MlflowClient

            mlflow.set_tracking_uri(uri)
            cliente_mlflow = cliente_mlflow or MlflowClient(tracking_uri=uri)
            carregar_pyfunc = carregar_pyfunc or mlflow.pyfunc.load_model
        except Exception as exc:
            return {
                nome: {"status": "erro_mlflow", "versao": None, "modelo": None, "erro": str(exc)}
                for nome in MODELOS
            }

    carregados: dict[str, dict[str, Any]] = {}
    for nome in MODELOS:
        try:
            mv = cliente_mlflow.get_model_version_by_alias(nome, "em-uso")
            versao = str(getattr(mv, "version", "em-uso"))
            modelo = carregar_pyfunc(f"models:/{nome}@em-uso")
            carregados[nome] = {"status": "em_uso", "versao": versao, "modelo": modelo}
        except Exception as exc:
            carregados[nome] = {"status": "ausente", "versao": None, "modelo": None, "erro": str(exc)}
    return carregados


def versoes_carregadas(carregados: dict[str, dict[str, Any]]) -> dict[str, str]:
    """Extrai o mapa `{nome: versao}` dos modelos em uso para gravar em `contratos.Versoes.modelos`."""
    return {
        nome: str(info["versao"])
        for nome, info in carregados.items()
        if info.get("status") == "em_uso" and info.get("versao")
    }
