"""Exporta planilha CSV e página HTML para revisão dos 22 enunciados em quarentena e alertas de lei posterior."""
from __future__ import annotations

import argparse
import csv
from html import escape
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SITUACAO_JSON = ROOT / "worker/evidencia/situacao_precedentes.json"
LEI_POSTERIOR_JSON = ROOT / "worker/evidencia/precedentes_lei_posterior.json"


def coletar_quarentena(
    caminho_situacao: Path = SITUACAO_JSON,
    caminho_lei_posterior: Path = LEI_POSTERIOR_JSON,
) -> list[dict[str, Any]]:
    """Extrai os enunciados em quarentena (`cancelamento_noticiado`) e os alertas de lei posterior."""
    sit_dados = json.loads(caminho_situacao.read_text(encoding="utf-8"))
    lp_dados = json.loads(caminho_lei_posterior.read_text(encoding="utf-8")).get("precedentes", {})

    registros: list[dict[str, Any]] = []
    vistos: set[str] = set()

    for num, sit in sorted((sit_dados.get("sumulas") or {}).items()):
        if "cancelamento_noticiado" in str(sit) or "quarentena" in str(sit):
            pid = f"TST-SUM-{num}"
            vistos.add(pid)
            lp_info = lp_dados.get(pid) or {}
            registros.append(
                {
                    "precedente_id": pid,
                    "nome_citacao": f"Súmula {num} do TST",
                    "situacao_atual": str(sit),
                    "em_quarentena": True,
                    "alerta_lei_posterior": lp_info.get("alerta", ""),
                    "decisao_curadoria": "",
                    "observacao_advogado": "",
                }
            )

    for num, series in sorted((sit_dados.get("ojs") or {}).items()):
        if not isinstance(series, dict):
            continue
        for serie, sit in sorted(series.items()):
            if "cancelamento_noticiado" in str(sit) or "quarentena" in str(sit):
                pid = f"TST-OJ-{serie}-{num}"
                vistos.add(pid)
                lp_info = lp_dados.get(pid) or {}
                registros.append(
                    {
                        "precedente_id": pid,
                        "nome_citacao": f"OJ {num} da {serie} do TST",
                        "situacao_atual": str(sit),
                        "em_quarentena": True,
                        "alerta_lei_posterior": lp_info.get("alerta", ""),
                        "decisao_curadoria": "",
                        "observacao_advogado": "",
                    }
                )

    for pid, lp_info in sorted(lp_dados.items()):
        if pid in vistos:
            continue
        registros.append(
            {
                "precedente_id": pid,
                "nome_citacao": pid,
                "situacao_atual": "vigente_com_alerta_lei_posterior",
                "em_quarentena": False,
                "alerta_lei_posterior": lp_info.get("alerta", ""),
                "decisao_curadoria": "",
                "observacao_advogado": "",
            }
        )

    return registros


def exportar_revisao_quarentena(destino_dir: Path) -> tuple[Path, Path, int]:
    """Grava CSV e HTML para conferência da Curadoria jurídica."""
    itens = coletar_quarentena()
    destino_dir.mkdir(parents=True, exist_ok=True)
    csv_path = destino_dir / "quarentena_e_lei_posterior_curadoria.csv"
    html_path = destino_dir / "quarentena_e_lei_posterior_curadoria.html"

    campos = [
        "precedente_id",
        "nome_citacao",
        "situacao_atual",
        "em_quarentena",
        "alerta_lei_posterior",
        "decisao_curadoria",
        "observacao_advogado",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=campos)
        writer.writeheader()
        writer.writerows(itens)

    linhas_html = "\n".join(
        f"<tr><td>{escape(i['nome_citacao'])}</td>"
        f"<td>{escape(i['situacao_atual'])}</td>"
        f"<td>{'Sim' if i['em_quarentena'] else 'Não'}</td>"
        f"<td>{escape(i['alerta_lei_posterior'])}</td>"
        "<td>[ ] Confirmar cancelamento / [ ] Manter vigente</td></tr>"
        for i in itens
    )
    html = (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        "<title>Curadoria Lexai — Quarentena e Lei Posterior</title>"
        "<style>body{font-family:system-ui,sans-serif;margin:2rem}table{border-collapse:collapse;width:100%}"
        "th,td{border:1px solid #ccc;padding:0.5rem;text-align:left}</style></head><body>"
        f"<h1>Revisão da Curadoria — Quarentena e Lei Posterior ({len(itens)} itens)</h1>"
        "<table><thead><tr><th>Precedente</th><th>Situação atual</th><th>Quarentena</th>"
        "<th>Alerta de lei posterior</th><th>Decisão</th></tr></thead>"
        f"<tbody>{linhas_html}</tbody></table></body></html>"
    )
    html_path.write_text(html, encoding="utf-8")
    return csv_path, html_path, len(itens)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Exporta CSV e HTML da quarentena de precedentes para a Curadoria.")
    ap.add_argument("--destino", type=Path, default=ROOT / "dados/relatorios/precedentes/curadoria")
    args = ap.parse_args(argv)
    csv_p, html_p, total = exportar_revisao_quarentena(args.destino)
    print(f"Exportados {total} precedentes: {csv_p} e {html_p}")


if __name__ == "__main__":
    main()
