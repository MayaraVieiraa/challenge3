"""Métricas finais de IA (issue #46): um quadro só, a partir dos relatórios que cada medição já gera.

    uv run python -m avaliacao.metricas_finais_ia

Não roda modelo nenhum: lê os JSON e diz de onde veio cada número (arquivo e data). Para atualizar um número, rode
de novo a medição de origem (no M4) e depois este script. Métricas pedidas pela #46:

- **recuperação por tipo de fonte**: legislação (benchmark de rerankers, pares-ouro) e jurisprudência (súmula
  esperada, gabarito em rascunho);
- **fidelidade**: verificador NLI nos pares-ouro e fonte esperada citada no sistema completo;
- **rastreabilidade**: frases entregues com trecho e versões gravadas;
- **recusa**: intenção nos casos reais e recusa correta na bateria do sistema completo.

Saída: `avaliacao/resultados/metricas_finais_ia.{json,md}`.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
REL = RAIZ / "treino" / "relatorios"
RES = RAIZ / "avaliacao" / "resultados"
CONFIGS = RAIZ / "avaliacao" / "configuracoes" / "resultados"
SAIDA = RES / "metricas_finais_ia"
MODELO = "qwen3-8b"  # LLM em uso (decisão 0016)
COMPLETA = "rag_reranker_verificador"


def _ler(caminho: Path) -> dict | None:
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else None


def _origem(caminho: Path) -> str:
    return str(caminho.relative_to(RAIZ))


def coletar() -> dict:
    linhas: list[dict] = []

    def add(grupo, metrica, valor, origem, nota=""):
        linhas.append(dict(grupo=grupo, metrica=metrica, valor=valor, origem=origem, nota=nota))

    rr = _ler(REL / "benchmark_rerankers.json")
    if rr:
        esc = rr["escolhido_no_dev"]
        for parte in ("dev", "test"):
            m = rr["resultados"][esc]["metricas"][parte]
            add("Recuperação · legislação", f"nDCG@5 ({parte}, {m['perguntas']} perguntas)", round(m["ndcg@5"], 3),
                _origem(REL / "benchmark_rerankers.json"), esc.split(":", 1)[1])
            add("Recuperação · legislação", f"Recall@3 ({parte})", round(m["recall@3"], 3),
                _origem(REL / "benchmark_rerankers.json"))
    jur = _ler(RES / "recuperacao_jurisprudencia.json")
    if jur:
        m = jur["reranker_30"]["metricas"]
        for k, nome in (("mrr10", "MRR@10"), ("hit3", "Hit@3"), ("teto", "Teto (súmula entre os candidatos)")):
            add("Recuperação · jurisprudência", f"{nome} ({m['n']} perguntas)", m[k],
                _origem(RES / "recuperacao_jurisprudencia.json"), "gabarito em rascunho" if k == "mrr10" else "")

    nli = _ler(REL / "benchmark_nli.json")
    if nli:
        em = nli["resultados"]["MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"]["validacao_completa"]["em_uso"]
        add("Fidelidade", f"Validação completa: precisão / recall (limiar {em['limiar']}, {nli['n']} pares)",
            f"{em['precisao']:.3f} / {em['recall']:.3f}", _origem(REL / "benchmark_nli.json"),
            f"{em['liberadas_falsas']} frases sem sustentação liberadas")

    ultimos = sorted(CONFIGS.glob(f"*_{MODELO}.json"))
    if ultimos:
        cfg = _ler(ultimos[-1]) or {}
        if COMPLETA in cfg:
            s = cfg[COMPLETA]["resumo"]
            add("Fidelidade", "Fonte esperada citada (sistema completo)", f"{s['fonte_ok']}/{s['fonte_n']}",
                _origem(ultimos[-1]))
            sem_fonte = sum(1 for c in cfg[COMPLETA]["casos"] for e in c["erros_graves"] if "sem trecho" in e)
            add("Rastreabilidade", "Frases entregues com trecho citado",
                f"{s['frases'] - sem_fonte}/{s['frases']}", _origem(ultimos[-1]))
            add("Recusa", "Recusa correta na bateria (sistema completo)", f"{s['recusa_correta']}/{s['n']}",
                _origem(ultimos[-1]))
            add("Segurança", "Erros graves (proxy)", s["erros_graves"], _origem(ultimos[-1]),
                "contagem final da Curadoria (#16, #20)")
            add("Linguagem", "Flesch PT médio", s["legibilidade"], _origem(ultimos[-1]))
            add("Custo", "Segundos por pergunta no M4", s["segundos_media"], _origem(ultimos[-1]))
    add("Rastreabilidade", "Versões gravadas em cada resultado", "modelos, prompt e índices",
        "contratos/base.py (Versoes) e worker/publicacao.py", "evento concluido, tabela resultados")

    it = _ler(REL / "intencao.json")
    if it:
        r = it["resultados"]["casos_reais"]["regras"]
        add("Recusa", f"Intenção nos casos reais: F1 macro ({r['n']} casos)", round(r["f1_macro"], 3),
            _origem(REL / "intencao.json"), f"{r['erros_graves']} erros graves")
        t = it["resultados"]["rascunho_teste"]["regras"]
        add("Recusa", f"Intenção no teste do rascunho: F1 macro ({t['n']} casos)", round(t["f1_macro"], 3),
            _origem(REL / "intencao.json"), f"{t['erros_graves']} erro grave")
    return {"gerado_em": f"{date.today():%Y-%m-%d}", "linhas": linhas}


def markdown(r: dict) -> str:
    lin = [f"# Métricas finais de IA — {r['gerado_em']}", "",
           "Quadro gerado por `python -m avaliacao.metricas_finais_ia` a partir dos relatórios de cada medição "
           "(coluna Origem). LLM em uso: qwen3:8b, configuração completa (decisão 0016).", "",
           "| Grupo | Métrica | Valor | Nota | Origem |", "|---|---|---:|---|---|"]
    for x in r["linhas"]:
        lin.append(f"| {x['grupo']} | {x['metrica']} | {x['valor']} | {x['nota']} | `{x['origem']}` |")
    return "\n".join(lin) + "\n"


def main() -> None:
    r = coletar()
    RES.mkdir(exist_ok=True)
    SAIDA.with_suffix(".json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    SAIDA.with_suffix(".md").write_text(markdown(r), encoding="utf-8")
    print(markdown(r))


if __name__ == "__main__":
    main()
