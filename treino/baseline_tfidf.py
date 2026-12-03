"""Baseline TF-IDF + Regressão Logística (Eng. de ML): sempre treinado e avaliado antes do BERTimbau."""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from treino.comum import (  # noqa: E402
    calibrar_limiar_abstencao,
    carregar_jsonl,
    garantir_sem_vazamento,
    metricas_classificacao,
    registrar_mlflow,
)

TAREFAS_SUPORTADAS = ("classificador_tipo_fase", "resultado_pedido", "intencao_guarda")


def treinar_baseline(
    treino: list[dict[str, Any]],
    validacao: list[dict[str, Any]],
    *,
    tarefa: str = "classificador_tipo_fase",
    campo_texto: str = "texto",
    campo_rotulo: str = "rotulo",
    saida_dir: Path | None = None,
) -> dict[str, Any]:
    """Treina pipeline TF-IDF + Regressão Logística, calibra limiar e salva artefato + métricas."""
    if tarefa not in TAREFAS_SUPORTADAS:
        raise ValueError(f"Tarefa desconhecida: {tarefa}. Use uma de {TAREFAS_SUPORTADAS}.")
    garantir_sem_vazamento(treino, validacao)

    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    x_tr = [str(r[campo_texto]) for r in treino]
    y_tr = [str(r[campo_rotulo]) for r in treino]
    x_va = [str(r[campo_texto]) for r in validacao]
    y_va = [str(r[campo_rotulo]) for r in validacao]

    modelo = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=20000)),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
        ]
    )
    modelo.fit(x_tr, y_tr)

    probs = modelo.predict_proba(x_va)
    classes = list(modelo.classes_)
    y_pred: list[str] = []
    confs: list[float] = []
    for linha in probs:
        idx = int(linha.argmax())
        y_pred.append(str(classes[idx]))
        confs.append(float(linha[idx]))

    metricas = metricas_classificacao(y_va, y_pred)
    limiar = calibrar_limiar_abstencao(y_va, y_pred, confs)
    relatorio = {
        "modelo": "baseline_tfidf_logreg",
        "tarefa": tarefa,
        "limiar_abstencao": limiar,
        "metricas_validacao": metricas,
    }

    artefatos: list[Path] = []
    if saida_dir is not None:
        saida_dir.mkdir(parents=True, exist_ok=True)
        arq_modelo = saida_dir / f"{tarefa}_baseline.pkl"
        arq_relatorio = saida_dir / f"{tarefa}_baseline_metricas.json"
        with arq_modelo.open("wb") as f:
            pickle.dump({"pipeline": modelo, "limiar": limiar, "tarefa": tarefa}, f)
        arq_relatorio.write_text(json.dumps(relatorio, indent=2, ensure_ascii=False), encoding="utf-8")
        artefatos = [arq_modelo, arq_relatorio]

    run_id = registrar_mlflow(
        experimento=f"lexai-{tarefa}",
        nome_execucao=f"{tarefa}-baseline-tfidf",
        parametros={"modelo": "tfidf_logreg", "ngram_range": "1-2", "treino_n": len(treino), "val_n": len(validacao)},
        metricas={
            "val_acuracia": metricas["acuracia"],
            "val_macro_f1": metricas["macro_f1"],
            "limiar_abstencao": limiar,
            "inversoes_resultado": float(metricas["inversoes_procedente_improcedente"]),
        },
        artefatos=artefatos,
    )
    relatorio["mlflow_run_id"] = run_id
    return relatorio


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Treina baseline TF-IDF + Regressão Logística.")
    ap.add_argument("--tarefa", choices=TAREFAS_SUPORTADAS, default="classificador_tipo_fase")
    ap.add_argument("--treino", type=Path, required=True)
    ap.add_argument("--validacao", type=Path, required=True)
    ap.add_argument("--campo-texto", default="texto")
    ap.add_argument("--campo-rotulo", default="rotulo")
    ap.add_argument("--saida", type=Path, default=ROOT / "models/baselines")
    args = ap.parse_args(argv)

    res = treinar_baseline(
        carregar_jsonl(args.treino),
        carregar_jsonl(args.validacao),
        tarefa=args.tarefa,
        campo_texto=args.campo_texto,
        campo_rotulo=args.campo_rotulo,
        saida_dir=args.saida,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
