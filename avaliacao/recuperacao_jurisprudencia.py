"""Recuperação de jurisprudência no índice atual (issue #11): onde a súmula esperada aparece no ranking.

    uv run --group worker python -m avaliacao.recuperacao_jurisprudencia

Gabarito: `avaliacao/dados/jurisprudencia/perguntas_sumulas_rascunho.jsonl` (rascunho, aguarda a Curadoria). Para
cada pergunta mede, só entre os trechos de jurisprudência do ranking: posição da súmula esperada → Hit@1, Hit@3
(é o que a Pesquisa entrega: 3 por tipo de fonte), MRR@10 e o teto (a súmula está entre os candidatos?).
Compara sem reranker (RRF) e com o reranker em uso, com 30 e 60 candidatos.
Saída: `avaliacao/resultados/recuperacao_jurisprudencia.{json,md}`.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
GABARITO = AQUI / "dados" / "jurisprudencia" / "perguntas_sumulas_rascunho.jsonl"
SAIDA = AQUI / "resultados" / "recuperacao_jurisprudencia"


def posicao(buscador, pergunta: str, esperadas: set[str], candidatos: int, reranker: bool) -> int | None:
    """Posição (1 = primeira) da primeira súmula esperada entre os trechos de jurisprudência do ranking."""
    ordem, _ = buscador.ranking(pergunta, candidatos=candidatos, reranker=reranker)
    jur = [buscador.docs[int(i)]["id"] for i in ordem if buscador.docs[int(i)]["tipo_fonte"] != "lei"]
    return next((p for p, ident in enumerate(jur, 1) if ident.removeprefix("jur:") in esperadas), None)


def metricas(posicoes: list[int | None]) -> dict:
    n = len(posicoes)
    return dict(n=n, teto=round(sum(p is not None for p in posicoes) / n, 3),
                hit1=round(sum(p == 1 for p in posicoes) / n, 3),
                hit3=round(sum(p is not None and p <= 3 for p in posicoes) / n, 3),
                mrr10=round(sum(1 / p for p in posicoes if p is not None and p <= 10) / n, 3))


def main() -> None:
    from worker.evidencia.agentes.buscadores import BuscadorLocal
    from worker.evidencia.agentes.montagem import JURISPRUDENCIA_PADRAO
    from worker.modelos.registro import em_uso

    rr = em_uso()["reranker"]
    casos = [json.loads(x) for x in GABARITO.read_text(encoding="utf-8").splitlines() if x.strip()]
    b = BuscadorLocal(jurisprudencia=JURISPRUDENCIA_PADRAO, reranker_modelo=rr.repo, reranker_revisao=rr.revisao)
    configs = {f"{'reranker' if r else 'rrf'}_{c}": (c, r) for r in (False, True) for c in (30, 60)}
    res: dict = {}
    for nome, (cand, rer) in configs.items():
        pos = {c["id"]: posicao(b, c["pergunta"], set(c["sumulas_esperadas"]), cand, rer) for c in casos}
        res[nome] = dict(metricas=metricas(list(pos.values())), posicoes=pos)
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    lin = [f"# Recuperação de jurisprudência — {date.today():%d/%m/%Y}", "",
           f"Gabarito em rascunho: {len(casos)} perguntas com a súmula esperada (`{GABARITO.relative_to(AQUI.parent)}`). "
           "Posição contada só entre os trechos de jurisprudência; a Pesquisa entrega os 3 primeiros.", "",
           "| Configuração | Teto (súmula entre os candidatos) | Hit@1 | Hit@3 | MRR@10 |", "|---|---:|---:|---:|---:|"]
    for nome, r in res.items():
        m = r["metricas"]
        lin.append(f"| `{nome}` | {m['teto']} | {m['hit1']} | {m['hit3']} | {m['mrr10']} |")
    lin += ["", "| Pergunta | " + " | ".join(res) + " |", "|---|" + "---:|" * len(res)]
    for c in casos:
        lin.append(f"| {c['id']} | " + " | ".join(str(res[n]["posicoes"][c["id"]] or "—") for n in res) + " |")
    SAIDA.with_suffix(".md").write_text("\n".join(lin) + "\n", encoding="utf-8")
    print("\n".join(lin))


if __name__ == "__main__":
    main()
