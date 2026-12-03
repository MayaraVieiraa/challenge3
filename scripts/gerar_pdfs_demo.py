"""PDFs da demo a partir dos documentos sintéticos (avaliacao/multimodal/documentos/*.txt), com quebra de linha.

    uv run --group worker python scripts/gerar_pdfs_demo.py [pasta_saida]

Saída padrão: dados/output/demo/ (fora do Git). Os documentos são fictícios; servem para a demo, para imprimir e
fotografar (issue #88) e para testar o app. Nunca use documento real de alguém.
"""
import sys
import textwrap
from pathlib import Path

import pymupdf

RAIZ = Path(__file__).resolve().parents[1]


def gerar(txt: Path, pdf: Path, largura: int = 95) -> None:
    linhas: list[str] = []
    for paragrafo in txt.read_text(encoding="utf-8").split("\n"):
        linhas += textwrap.wrap(paragrafo, largura) or [""]
    doc = pymupdf.open()
    pagina, y = None, 800
    for linha in linhas:
        if pagina is None or y > 790:
            pagina, y = doc.new_page(), 50
        pagina.insert_text((50, y), linha, fontsize=9, fontname="helv")
        y += 13
    doc.save(pdf)


if __name__ == "__main__":
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "dados" / "output" / "demo"
    saida.mkdir(parents=True, exist_ok=True)
    for txt in sorted((RAIZ / "avaliacao" / "multimodal" / "documentos").glob("*.txt")):
        gerar(txt, saida / f"{txt.stem}.pdf")
        print(saida / f"{txt.stem}.pdf")
