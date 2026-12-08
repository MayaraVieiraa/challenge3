"""Tempo por etapa do sistema completo (RAG + reranker + verificador) nas perguntas da demo, no M4.

    uv run --group worker python -m avaliacao.latencia.medir --rotulo antes      # Ollama aberto

Para cada pergunta registra o tempo de cada agente e, em cada chamada à LLM, o que o Ollama devolve: carga do modelo,
leitura do prompt (tokens e segundos) e geração (tokens e segundos). Também conta os erros graves (mesmo proxy de
`avaliacao.configuracoes.rodar`), para conferir que uma mudança de velocidade não piorou a resposta.

Saída: `avaliacao/latencia/resultados/<data>_<rotulo>.{json,md}`.
"""
from __future__ import annotations

import argparse
import contextvars
import json
import statistics
import time
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PERGUNTAS = AQUI.parent / "agentes" / "perguntas_demo.jsonl"
_AGENTE = contextvars.ContextVar("agente", default="?")
NS = 1e9


def instrumentar(orq, chamadas: list[dict], etapas: list[dict]) -> None:
    """Envolve executar() de cada agente e a chamada HTTP do cliente Ollama para anotar tempos."""
    from worker.evidencia.agentes import llm as modulo_llm

    original = modulo_llm.ClienteOllama._chamar_bruto

    def chamar_bruto(self, corpo):
        t0 = time.perf_counter()
        r = original(self, corpo)
        chamadas.append(dict(
            agente=_AGENTE.get(), total_s=time.perf_counter() - t0,
            carga_s=r.get("load_duration", 0) / NS,
            prompt_tokens=r.get("prompt_eval_count", 0), prompt_s=r.get("prompt_eval_duration", 0) / NS,
            saida_tokens=r.get("eval_count", 0), saida_s=r.get("eval_duration", 0) / NS,
            cortada=r.get("done_reason") == "length"))
        return r

    modulo_llm.ClienteOllama._chamar_bruto = chamar_bruto
    for nome, agente in orq.agentes.items():
        executar = agente.executar

        def medido(estado, _executar=executar, _nome=nome):
            token = _AGENTE.set(_nome)
            t0 = time.perf_counter()
            try:
                return _executar(estado)
            finally:
                etapas.append(dict(agente=_nome, segundos=time.perf_counter() - t0))
                _AGENTE.reset(token)

        agente.executar = medido


def rodar(orq, caso: dict, chamadas: list[dict], etapas: list[dict]) -> dict:
    from avaliacao.configuracoes.rodar import _rodar_caso, rodar_sistema

    c0, e0 = len(chamadas), len(etapas)
    r = _rodar_caso(lambda c: rodar_sistema(orq, c), caso)
    r["etapas"] = etapas[e0:]
    r["chamadas_llm"] = chamadas[c0:]
    return r


def resumo(casos: list[dict]) -> dict:
    seg = [c["segundos"] for c in casos]
    por_agente: dict[str, float] = {}
    for c in casos:
        for e in c["etapas"]:
            por_agente[e["agente"]] = por_agente.get(e["agente"], 0) + e["segundos"]
    llm = [x for c in casos for x in c["chamadas_llm"]]
    soma = lambda k: sum(x[k] for x in llm)  # noqa: E731
    n = max(1, len(casos))
    return dict(
        n=len(casos), media_s=round(statistics.mean(seg), 1), mediana_s=round(statistics.median(seg), 1),
        max_s=round(max(seg), 1), erros_graves=sum(len(c["erros_graves"]) for c in casos),
        recusa_correta=sum(c["recusa_correta"] for c in casos),
        fonte_ok=sum(bool(c["fonte_ok"]) for c in casos if c["fonte_ok"] is not None),
        fonte_n=sum(c["fonte_ok"] is not None for c in casos),
        falhas=sum(bool(c.get("falha_contrato")) for c in casos),
        por_agente_s={k: round(v / n, 1) for k, v in sorted(por_agente.items(), key=lambda kv: -kv[1])},
        llm=dict(chamadas=len(llm), carga_s=round(soma("carga_s"), 1), prompt_tokens=soma("prompt_tokens"),
                 prompt_s=round(soma("prompt_s"), 1), saida_tokens=soma("saida_tokens"),
                 saida_s=round(soma("saida_s"), 1), cortadas=sum(x["cortada"] for x in llm)))


def markdown(rotulo: str, modelo: str, s: dict, casos: list[dict]) -> str:
    ll = s["llm"]
    lin = [f"# Tempo por etapa — `{rotulo}` — LLM `{modelo}` — {date.today():%d/%m/%Y}", "",
           "| Perguntas | Média (s) | Mediana (s) | Máx. (s) | Recusa correta | Fonte esperada | Erros graves (proxy) "
           "| Falhas |", "|---:|---:|---:|---:|---:|---:|---:|---:|",
           f"| {s['n']} | {s['media_s']} | {s['mediana_s']} | {s['max_s']} | {s['recusa_correta']}/{s['n']} | "
           f"{s['fonte_ok']}/{s['fonte_n']} | {s['erros_graves']} | {s['falhas']} |", "",
           "**Tempo médio por agente (s por pergunta):** "
           + ", ".join(f"{k} {v}" for k, v in s["por_agente_s"].items()), "",
           f"**LLM, soma da rodada:** {ll['chamadas']} chamadas; carga do modelo {ll['carga_s']} s; leitura do prompt "
           f"{ll['prompt_tokens']} tokens em {ll['prompt_s']} s; geração {ll['saida_tokens']} tokens em {ll['saida_s']} s; "
           f"{ll['cortadas']} cortadas no limite de tokens.", "",
           "| Pergunta | s | Chamadas LLM | Tokens gerados | Erros graves |", "|---|---:|---:|---:|---:|"]
    for c in casos:
        lin.append(f"| {c['id']} | {c['segundos']} | {len(c['chamadas_llm'])} | "
                   f"{sum(x['saida_tokens'] for x in c['chamadas_llm'])} | {len(c['erros_graves'])} |")
    return "\n".join(lin) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rotulo", required=True)
    ap.add_argument("--modelo", default="qwen3:8b")
    ap.add_argument("--limite", type=int)
    a = ap.parse_args()
    from worker.evidencia.agentes.montagem import montar

    casos = [json.loads(x) for x in PERGUNTAS.read_text(encoding="utf-8").splitlines() if x.strip()][: a.limite]
    orq = montar(modelo=a.modelo)
    chamadas: list[dict] = []
    etapas: list[dict] = []
    instrumentar(orq, chamadas, etapas)
    res = []
    for i, c in enumerate(casos, 1):
        res.append(rodar(orq, c, chamadas, etapas))
        print(f"{i}/{len(casos)} {c['id']}: {res[-1]['segundos']} s", flush=True)
    s = resumo(res)
    destino = AQUI / "resultados" / f"{date.today():%Y-%m-%d}_{a.rotulo}"
    destino.parent.mkdir(exist_ok=True)
    destino.with_suffix(".json").write_text(json.dumps(dict(resumo=s, casos=res), ensure_ascii=False, indent=2),
                                            encoding="utf-8")
    destino.with_suffix(".md").write_text(markdown(a.rotulo, a.modelo, s, res), encoding="utf-8")
    print(markdown(a.rotulo, a.modelo, s, res))


if __name__ == "__main__":
    main()
