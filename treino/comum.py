"""Utilidades compartilhadas pelos scripts de treino e benchmark (Eng. de ML e MLOps).

Todo experimento registra no MLflow: commit do código, hash dos dados e máquina. Sem isso o resultado não
entra em decisão nenhuma (manual, "Rastrear todo experimento").
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
RELATORIOS = RAIZ / "treino" / "relatorios"
TRACKING_PADRAO = "http://127.0.0.1:15000"


def sha256_arquivo(caminho: str | Path, bloco: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        while chunk := f.read(bloco):
            h.update(chunk)
    return h.hexdigest()


def commit_atual() -> str:
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=RAIZ, text=True).strip()
        sujo = subprocess.run(["git", "diff", "--quiet"], cwd=RAIZ).returncode != 0
        return sha + ("-sujo" if sujo else "")
    except (OSError, subprocess.CalledProcessError):
        return os.environ.get("LEXAI_GIT_COMMIT", "desconhecido")  # contêiner sem .git (Airflow): commit do build


def maquina() -> dict[str, str]:
    info = {"so": platform.platform(), "python": platform.python_version(), "cpu": platform.processor()}
    try:
        info["chip"] = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        info["ram_gb"] = str(round(int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True)) / 2**30))
    except (OSError, subprocess.CalledProcessError):
        pass
    return info


def _servidor_no_ar(uri: str) -> bool:
    if not uri.startswith("http"):
        return True
    import urllib.request

    try:
        urllib.request.urlopen(uri.rstrip("/") + "/health", timeout=3)
        return True
    except OSError:
        return False


def iniciar_mlflow(experimento: str):
    """Configura o MLflow do Compose (ou MLFLOW_TRACKING_URI) e devolve o módulo pronto para uso.

    Se o servidor não responde (pipeline rodando sem `make up`), registra num SQLite local (`mlflow.db`, fora do Git)
    em vez de falhar: o experimento continua rastreado e pode ser reenviado depois."""
    import mlflow

    uri = os.environ.get("MLFLOW_TRACKING_URI", TRACKING_PADRAO)
    if not _servidor_no_ar(uri):
        local = f"sqlite:///{RAIZ / 'mlflow.db'}"
        print(f"[mlflow] {uri} fora do ar; registrando em {local}", flush=True)
        uri = local
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment(experimento)
    return mlflow


def tags_padrao(**extra: str) -> dict[str, str]:
    tags = {"git_commit": commit_atual(), "cargo": "eng-ml", **{f"maquina.{k}": v for k, v in maquina().items()}}
    tags.update(extra)
    return tags


def parametros(secao: str) -> dict:
    """Seção de params.yaml (rastreado pelo DVC); {} se o arquivo ou a seção não existem."""
    import yaml

    arq = RAIZ / "params.yaml"
    if not arq.exists():
        return {}
    return (yaml.safe_load(arq.read_text(encoding="utf-8")) or {}).get(secao, {}) or {}


def salvar_json(obj, caminho: str | Path) -> Path:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return caminho


# --- Utilitários dos scripts de treino supervisionado (baseline_tfidf, bertimbau_lora), vindos da integração v3.6 ---
def carregar_jsonl(caminho: Path) -> list[dict[str, Any]]:
    if not caminho.is_file():
        raise FileNotFoundError(f"Arquivo de dados não encontrado: {caminho}")
    return [json.loads(linha) for linha in caminho.read_text(encoding="utf-8").splitlines() if linha.strip()]


def garantir_sem_vazamento(
    treino: list[dict[str, Any]],
    validacao: list[dict[str, Any]],
    *,
    campo_processo: str = "processo_id",
) -> None:
    """Garante que nenhum `processo_id` do treino apareça na validação."""
    p_treino = {str(r.get(campo_processo) or r.get("id")) for r in treino}
    p_val = {str(r.get(campo_processo) or r.get("id")) for r in validacao}
    sobrepostos = p_treino & p_val
    if sobrepostos:
        raise ValueError(f"Vazamento de processos entre treino e validação: {sorted(sobrepostos)[:5]}")


def metricas_classificacao(y_true: list[str], y_pred: list[str]) -> dict[str, Any]:
    """Calcula acurácia, F1 por classe, macro F1 e confusão crítica `procedente` <-> `improcedente`."""
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("y_true e y_pred devem ter o mesmo tamanho e não ser vazios.")
    classes = sorted(set(y_true) | set(y_pred))
    matriz: Counter[tuple[str, str]] = Counter(zip(y_true, y_pred, strict=True))
    por_classe: dict[str, dict[str, float]] = {}

    for cls in classes:
        tp = matriz[(cls, cls)]
        fp = sum(matriz[(t, cls)] for t in classes if t != cls)
        fn = sum(matriz[(cls, p)] for p in classes if p != cls)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        por_classe[cls] = {"precisao": prec, "recall": rec, "f1": f1}

    acuracia = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t == p) / len(y_true)
    macro_f1 = sum(por_classe[c]["f1"] for c in classes) / len(classes)
    inversoes_resultado = matriz[("procedente", "improcedente")] + matriz[("improcedente", "procedente")]
    return {
        "total": len(y_true),
        "acuracia": acuracia,
        "macro_f1": macro_f1,
        "por_classe": por_classe,
        "inversoes_procedente_improcedente": inversoes_resultado,
    }


def calibrar_limiar_abstencao(
    y_true: list[str],
    y_pred: list[str],
    confiancas: list[float],
    *,
    precisao_alvo: float = 0.85,
) -> float:
    """Escolhe o menor limiar de confiança na validação que atinge `precisao_alvo` nas previsões aceitas."""
    candidatos = sorted(set(round(c, 2) for c in confiancas) | {0.4, 0.5, 0.6, 0.7, 0.8, 0.9})
    melhor = 0.5
    for limiar in candidatos:
        aceitos = [(t, p) for t, p, c in zip(y_true, y_pred, confiancas, strict=True) if c >= limiar]
        if not aceitos:
            continue
        prec = sum(1 for t, p in aceitos if t == p) / len(aceitos)
        if prec >= precisao_alvo:
            return float(limiar)
        melhor = float(limiar)
    return melhor


def registrar_mlflow(
    *,
    experimento: str,
    nome_execucao: str,
    parametros: dict[str, Any],
    metricas: dict[str, float],
    artefatos: list[Path] | None = None,
) -> str | None:
    """Registra execução no MLflow quando `MLFLOW_TRACKING_URI` está ativo e `mlflow` está instalado."""
    tracking_uri = os.getenv("MLFLOW_TRACKING_URI", "").strip()
    if not tracking_uri:
        return None
    try:
        import mlflow
    except ImportError:
        return None

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experimento)
    with mlflow.start_run(run_name=nome_execucao) as run:
        mlflow.log_params({k: str(v) for k, v in parametros.items()})
        mlflow.log_metrics({k: float(v) for k, v in metricas.items()})
        for art in artefatos or []:
            if art.exists():
                mlflow.log_artifact(str(art))
        return run.info.run_id
