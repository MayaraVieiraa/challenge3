"""Monitoramento semanal de deriva (Evidently + fallback estatístico PSI) e fila de aprendizado ativo."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


def calcular_psi(referencia: list[float], atual: list[float], bins: int = 5) -> float:
    """Calcula Population Stability Index (PSI) entre uma distribuição de referência e a atual."""
    if not referencia or not atual:
        return 0.0
    minimo = min(min(referencia), min(atual))
    maximo = max(max(referencia), max(atual))
    if maximo == minimo:
        return 0.0
    passo = (maximo - minimo) / bins

    def _dist(vals: list[float]) -> list[float]:
        cont = [0] * bins
        for v in vals:
            idx = min(bins - 1, max(0, int((v - minimo) / passo)))
            cont[idx] += 1
        total = len(vals)
        return [max(c / total, 1e-4) for c in cont]

    p_ref = _dist(referencia)
    p_atu = _dist(atual)
    return sum((a - r) * math.log(a / r) for r, a in zip(p_ref, p_atu, strict=True))


def gerar_relatorio_deriva(
    referencia: list[dict[str, Any]],
    atual: list[dict[str, Any]],
    *,
    limiar_confianca: float = 0.6,
    saida_html: Path | None = None,
) -> dict[str, Any]:
    """Compara referência x produção (Evidently quando disponível) e separa fila de aprendizado ativo sem PII."""
    conf_ref = [float(r.get("confianca", 1.0)) for r in referencia]
    conf_atu = [float(r.get("confianca", 1.0)) for r in atual]
    psi_conf = calcular_psi(conf_ref, conf_atu)

    usou_evidently = False
    if saida_html is not None:
        try:
            import pandas as pd
            from evidently.metric_preset import DataDriftPreset
            from evidently.report import Report

            df_ref = pd.DataFrame(
                [
                    {"confianca": r.get("confianca", 1.0), "tipo": r.get("tipo_documento", "desconhecido")}
                    for r in referencia
                ]
            )
            df_atu = pd.DataFrame(
                [
                    {"confianca": r.get("confianca", 1.0), "tipo": r.get("tipo_documento", "desconhecido")}
                    for r in atual
                ]
            )
            report = Report(metrics=[DataDriftPreset()])
            report.run(reference_data=df_ref, current_data=df_atu)
            saida_html.parent.mkdir(parents=True, exist_ok=True)
            report.save_html(str(saida_html))
            usou_evidently = True
        except Exception:
            usou_evidently = False

    fila_aprendizado_ativo = [
        {
            "tarefa_id": str(r.get("tarefa_id", "")),
            "tipo_documento": r.get("tipo_documento"),
            "confianca": float(r.get("confianca", 0.0)),
            "motivo": "abaixo_limiar_confianca",
        }
        for r in atual
        if float(r.get("confianca", 1.0)) < limiar_confianca
    ]

    return {
        "referencia_n": len(referencia),
        "atual_n": len(atual),
        "psi_confianca": psi_conf,
        "deriva_detectada": psi_conf > 0.25,
        "evidently_gerado": usou_evidently,
        "taxa_abstencao_atual": (len(fila_aprendizado_ativo) / len(atual)) if atual else 0.0,
        "fila_aprendizado_ativo": fila_aprendizado_ativo,
    }


def salvar_relatorio_deriva(relatorio: dict[str, Any], destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(relatorio, indent=2, ensure_ascii=False), encoding="utf-8")
