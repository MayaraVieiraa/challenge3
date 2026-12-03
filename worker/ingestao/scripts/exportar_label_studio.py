"""Exporta lotes anonimizados para o Label Studio (com >=20% de dupla anotação) e mede kappa de Cohen."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def calcular_kappa_cohen(anotador_a: list[str], anotador_b: list[str]) -> float:
    """Calcula o coeficiente kappa de Cohen entre dois anotadores."""
    if len(anotador_a) != len(anotador_b) or not anotador_a:
        raise ValueError("As listas de anotações devem ter o mesmo tamanho e não ser vazias.")
    n = len(anotador_a)
    acordo = sum(1 for a, b in zip(anotador_a, anotador_b) if a == b) / n
    ca = Counter(anotador_a)
    cb = Counter(anotador_b)
    classes = set(ca) | set(cb)
    esperado = sum((ca[c] / n) * (cb[c] / n) for c in classes)
    if esperado >= 1.0:
        return 1.0 if acordo == 1.0 else 0.0
    return (acordo - esperado) / (1.0 - esperado)


def gerar_tarefas_label_studio(
    registros: list[dict[str, Any]],
    *,
    fracao_dupla: float = 0.25,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Prepara tarefas JSON para importação no Label Studio, marcando >=20% para dupla anotação."""
    if fracao_dupla < 0.20:
        raise ValueError("O manual exige pelo menos 20% dos documentos com dupla anotação.")
    ordenados = sorted(
        registros,
        key=lambda r: hashlib.sha256(f"{seed}:{r.get('id', '')}".encode()).hexdigest(),
    )
    qtd_dupla = max(1, round(len(ordenados) * fracao_dupla)) if ordenados else 0
    duplos = {str(r.get("id")) for r in ordenados[:qtd_dupla]}

    tarefas = []
    for reg in registros:
        rid = str(reg.get("id", ""))
        tarefas.append(
            {
                "data": {
                    "id": rid,
                    "processo_id": reg.get("processo_id", rid),
                    "texto": reg.get("texto", ""),
                    "dupla_anotacao": rid in duplos,
                }
            }
        )
    return tarefas


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Exporta JSONL anonimizado para tarefas do Label Studio.")
    ap.add_argument("--entrada", type=Path, required=True)
    ap.add_argument("--saida", type=Path, required=True)
    ap.add_argument("--fracao-dupla", type=float, default=0.25)
    args = ap.parse_args(argv)

    registros = [json.loads(l) for l in args.entrada.read_text(encoding="utf-8").splitlines() if l.strip()]
    tarefas = gerar_tarefas_label_studio(registros, fracao_dupla=args.fracao_dupla)
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(json.dumps(tarefas, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Exportadas {len(tarefas)} tarefas para {args.saida}")


if __name__ == "__main__":
    main()
