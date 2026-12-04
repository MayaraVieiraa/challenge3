"""Benchmark do Verificador NLI sobre pares-ouro (`sustenta`, `contradiz`, `nao_trata`)."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from worker.evidencia.verificador_v36 import Veredito, VerificadorNLI  # noqa: E402

CLASSES: tuple[Veredito, ...] = ("sustenta", "contradiz", "nao_trata")


def avaliar_pares_nli(
    pares: list[dict[str, Any]],
    verificador: Any,
) -> dict[str, Any]:
    """Mede F1 por classe, macro F1, detecção de erros graves e latência média."""
    if not pares:
        raise ValueError("Lista de pares NLI vazia.")

    matriz: Counter[tuple[str, str]] = Counter()
    erros_graves_total = 0
    erros_graves_bloqueados = 0
    inicio = time.monotonic()

    for par in pares:
        esperado = str(par["rotulo"])
        predito, _ = verificador.verificar(par["frase"], par["trecho"])
        matriz[(esperado, predito)] += 1
        if par.get("erro_grave"):
            erros_graves_total += 1
            if predito != "sustenta":
                erros_graves_bloqueados += 1

    duracao = time.monotonic() - inicio
    por_classe: dict[str, dict[str, float]] = {}
    for cls in CLASSES:
        tp = matriz[(cls, cls)]
        fp = sum(matriz[(esp, cls)] for esp in CLASSES if esp != cls)
        fn = sum(matriz[(cls, pred)] for pred in CLASSES if pred != cls)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        por_classe[cls] = {"precisao": prec, "recall": rec, "f1": f1}

    acuracia = sum(matriz[(c, c)] for c in CLASSES) / len(pares)
    macro_f1 = sum(por_classe[c]["f1"] for c in CLASSES) / len(CLASSES)

    return {
        "total_pares": len(pares),
        "acuracia": acuracia,
        "macro_f1": macro_f1,
        "por_classe": por_classe,
        "erros_graves_total": erros_graves_total,
        "erros_graves_bloqueados": erros_graves_bloqueados,
        "taxa_bloqueio_erro_grave": (erros_graves_bloqueados / erros_graves_total) if erros_graves_total else 1.0,
        "latencia_media_ms": (duracao * 1000.0) / len(pares),
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Benchmark do Verificador NLI sobre pares-ouro.")
    ap.add_argument("--pares", type=Path, default=ROOT / "avaliacao/pares_ouro/nli_seed_curadoria.jsonl")
    ap.add_argument(
        "--modelo",
        default=os.getenv("LEXAI_VERIFICADOR_MODELO", "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"),
    )
    args = ap.parse_args(argv)

    pares = [json.loads(linha) for linha in args.pares.read_text(encoding="utf-8").splitlines() if linha.strip()]
    resultado = avaliar_pares_nli(pares, VerificadorNLI(modelo_nome=args.modelo))
    print(json.dumps(resultado, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
