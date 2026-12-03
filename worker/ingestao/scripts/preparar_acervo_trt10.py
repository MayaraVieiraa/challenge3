"""Prepara o acervo do TRT-10: leitura, segmentação, anonimização e divisão congelada por processo."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from worker.leitura.anonimizador import anonimizar_texto, dividir_por_processo  # noqa: E402
from worker.leitura.leitor import ler_pdf  # noqa: E402
from worker.leitura.segmentador import segmentar  # noqa: E402


def preparar_acervo(origem: Path, destino: Path, *, seed: int = 42) -> dict[str, Any]:
    """Processa PDFs ou JSONLs crus de `origem` e grava `{treino,validacao,teste}.jsonl` anonimizados."""
    destino.mkdir(parents=True, exist_ok=True)
    registros: list[dict[str, Any]] = []
    totais_pii: Counter[str] = Counter()

    for pdf in sorted(origem.glob("*.pdf")):
        doc = ler_pdf(pdf.stem, str(pdf))
        segs = segmentar(doc)
        texto_bruto = "\n".join(t.texto for t in segs.trechos)
        texto_limpo, contagens = anonimizar_texto(texto_bruto)
        totais_pii.update(contagens)
        registros.append(
            {
                "id": pdf.stem,
                "processo_id": pdf.stem.split("_")[0],
                "origem": doc.origem,
                "qualidade_leitura": doc.qualidade_leitura,
                "texto": texto_limpo,
                "partes": [
                    {"id": t.id, "parte": t.parte, "texto": anonimizar_texto(t.texto)[0]}
                    for t in segs.trechos
                ],
            }
        )

    for jsonl in sorted(origem.glob("*.jsonl")):
        for idx, linha in enumerate(jsonl.read_text(encoding="utf-8").splitlines()):
            if not linha.strip():
                continue
            item = json.loads(linha)
            texto_limpo, contagens = anonimizar_texto(str(item.get("texto", "")))
            totais_pii.update(contagens)
            item = dict(item)
            item["id"] = str(item.get("id") or f"{jsonl.stem}_{idx}")
            item["processo_id"] = str(item.get("processo_id") or item["id"])
            item["texto"] = texto_limpo
            registros.append(item)

    if not registros:
        raise FileNotFoundError(f"Nenhum PDF ou JSONL encontrado em {origem}.")

    divisoes = dividir_por_processo(registros, seed=seed)
    contagens_div = {}
    for nome, itens in divisoes.items():
        (destino / f"{nome}.jsonl").write_text(
            "\n".join(json.dumps(x, ensure_ascii=False) for x in itens) + ("\n" if itens else ""),
            encoding="utf-8",
        )
        contagens_div[nome] = len(itens)

    manifesto = {
        "seed": seed,
        "total_registros": len(registros),
        "divisoes": contagens_div,
        "pii_removido_contagens": dict(totais_pii),
    }
    (destino / "manifesto_trt10.json").write_text(json.dumps(manifesto, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifesto


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Prepara e anonimiza acervo do TRT-10 para anotação e treino.")
    ap.add_argument("--origem", type=Path, default=ROOT / "dados/raw/trt10")
    ap.add_argument("--destino", type=Path, default=ROOT / "dados/processed/trt10")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)
    manifesto = preparar_acervo(args.origem, args.destino, seed=args.seed)
    print(json.dumps(manifesto, ensure_ascii=False))


if __name__ == "__main__":
    main()
