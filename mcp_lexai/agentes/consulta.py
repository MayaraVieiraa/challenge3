"""Agente de Consulta: o único que fala com o MCP. Não usa LLM e não interpreta: entrega os dados como vieram."""
from __future__ import annotations

import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from comum.datajud import Processo

RAIZ = Path(__file__).resolve().parents[2]


class FalhaNaConsulta(RuntimeError):
    pass


def servidor_stdio() -> StdioServerParameters:
    return StdioServerParameters(command=sys.executable, args=["-m", "mcp_lexai"], env={"PYTHONPATH": str(RAIZ)},
                                 cwd=str(RAIZ))


class AgenteConsulta:
    nome = "consulta"
    responsabilidade = ("Busca pelo MCP os metadados públicos do processo informado pela pessoa (ferramenta "
                        "consultar_processo) e entrega os dados estruturados, sem interpretar.")

    def __init__(self, servidor=None):
        """`servidor`: qualquer destino aceito por `mcp.Client`; por padrão inicia `python -m mcp_lexai`."""
        self.servidor = servidor

    async def consultar(self, numero: str, maximo_movimentos: int = 10) -> Processo:
        async with Client(self.servidor or servidor_stdio(), read_timeout_seconds=90) as cliente:
            r = await cliente.call_tool("consultar_processo",
                                        {"numero": numero, "maximo_movimentos": maximo_movimentos})
        if r.is_error:
            texto = " ".join(getattr(c, "text", "") for c in r.content).strip()
            raise FalhaNaConsulta(texto.removeprefix("Error executing tool consultar_processo: "))
        return Processo.model_validate(r.structured_content)
