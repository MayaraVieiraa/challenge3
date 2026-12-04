"""Painel de monitoramento da operação (issue #40), no terminal:

    uv run python -m worker.painel            # uma vez
    uv run python -m worker.painel --vigiar 5 # atualiza a cada 5 s (Ctrl+C sai)
    uv run python -m worker.painel --json     # para outro programa ler

Mostra, por fila: tarefas esperando, rodando e que falharam no RQ; espera na fila, latência até a primeira frase e
duração (p50 e p95 das últimas tarefas); falhas de hoje. E, por worker vivo: o pico de memória. Lê só o Redis
(métricas gravadas por `worker.metricas`), então roda em qualquer terminal sem carregar modelo.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time

from redis import Redis

from .filas import ORDEM_PRIORIDADE
from .metricas import chave_falhas, chave_serie
from .saude import CHAVE

SERIES = (("espera_fila_s", "espera na fila"), ("primeira_frase_s", "até a 1ª frase"), ("duracao_s", "duração total"))


def _percentis(valores: list[float]) -> dict:
    if not valores:
        return {"n": 0, "p50": None, "p95": None}
    ordenados = sorted(valores)
    p95 = ordenados[min(len(ordenados) - 1, round(0.95 * (len(ordenados) - 1)))]
    return {"n": len(valores), "p50": round(statistics.median(ordenados), 1), "p95": round(p95, 1)}


def coletar(redis: Redis) -> dict:
    from rq import Queue
    from rq.registry import FailedJobRegistry, StartedJobRegistry

    filas = {}
    for nome in ORDEM_PRIORIDADE:
        q = Queue(nome, connection=redis)
        linha: dict[str, object] = {"esperando": q.count,
                 "rodando": StartedJobRegistry(queue=q).count,
                 "falharam_rq": FailedJobRegistry(queue=q).count,
                 "falhas_hoje": int(redis.get(chave_falhas(nome)) or 0)}
        for serie, _ in SERIES:
            linha[serie] = _percentis([float(v) for v in redis.lrange(chave_serie(nome, serie), 0, -1)])
        filas[nome] = linha
    workers = []
    for chave in redis.scan_iter(CHAVE.format(host="*")):
        host = chave.decode().rsplit(":", 1)[-1]
        valor = redis.get(chave)
        try:
            memoria = float(valor or 0)
        except (TypeError, ValueError):
            memoria = None  # batimento de um worker antigo, que só gravava "1"
        workers.append({"host": host, "memoria_mb": memoria if memoria and memoria > 1 else None})
    return {"quando": time.strftime("%Y-%m-%d %H:%M:%S"), "workers": workers, "filas": filas}


def _fmt(p: dict) -> str:
    return "—" if not p["n"] else f"{p['p50']:.1f} / {p['p95']:.1f} s ({p['n']})"


def texto(d: dict) -> str:
    lin = [f"Lexai — painel de operação · {d['quando']}", ""]
    if not d["workers"]:
        lin.append("WORKER: nenhum vivo (sem batimento nos últimos 90 s)")
    for w in d["workers"]:
        mem = "—" if w["memoria_mb"] is None else f"{w['memoria_mb'] / 1024:.1f} GB de pico"
        lin.append(f"worker {w['host']}: vivo · memória {mem}")
    lin += ["", f"{'fila':<18}{'esperando':>10}{'rodando':>9}{'falhas hoje':>13}{'falharam (RQ)':>15}"]
    for nome, f in d["filas"].items():
        lin.append(f"{nome:<18}{f['esperando']:>10}{f['rodando']:>9}{f['falhas_hoje']:>13}{f['falharam_rq']:>15}")
    lin += ["", "tempos: p50 / p95 (n últimas tarefas)"]
    for nome, f in d["filas"].items():
        partes = [f"{rotulo} {_fmt(f[serie])}" for serie, rotulo in SERIES]
        lin.append(f"  {nome:<18}" + " · ".join(partes))
    return "\n".join(lin)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vigiar", type=float, metavar="S", help="atualiza a cada S segundos")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    redis = Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:16379/0"), socket_timeout=5)
    while True:
        d = coletar(redis)
        saida = json.dumps(d, ensure_ascii=False, indent=2) if a.json else texto(d)
        if a.vigiar:
            print("\033[2J\033[H" + saida, flush=True)
            time.sleep(a.vigiar)
        else:
            print(saida)
            return


if __name__ == "__main__":
    main()
