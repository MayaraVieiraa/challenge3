"""Consulta um processo pelo MCP e explica em linguagem simples.

    python -m mcp_lexai.agentes 0000000-00.0000.5.10.0000 [--com-ia] [--movimentos 10]
    python -m mcp_lexai.agentes --exemplo          # dados inventados, sem consultar o DataJud
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import anyio

from comum.datajud import Processo
from worker.evidencia.agentes.llm import ClienteOllama

from .consulta import AgenteConsulta, FalhaNaConsulta
from .explicador import AgenteExplicador

EXEMPLO = Path(__file__).with_name("exemplo.json")


def main() -> int:
    ap = argparse.ArgumentParser(prog="python -m mcp_lexai.agentes", description="Consulta e explica um processo.")
    ap.add_argument("numero", nargs="?", help="número do processo trabalhista")
    ap.add_argument("--exemplo", action="store_true", help="usa um processo inventado")
    ap.add_argument("--com-ia", action="store_true",
                    help="usa a LLM local nos movimentos fora do glossário (pode errar; padrão: só glossário)")
    ap.add_argument("--movimentos", type=int, default=10)
    a = ap.parse_args()
    if not a.exemplo and not a.numero:
        ap.error("informe o número do processo ou use --exemplo")
    try:
        processo = (Processo.model_validate_json(EXEMPLO.read_text(encoding="utf-8")) if a.exemplo
                    else anyio.run(AgenteConsulta().consultar, a.numero, a.movimentos))
    except FalhaNaConsulta as e:
        print(f"[consulta] {e}", file=sys.stderr)
        return 1
    print(AgenteExplicador(ClienteOllama() if a.com_ia else None).explicar(processo).texto())
    return 0


if __name__ == "__main__":
    sys.exit(main())
