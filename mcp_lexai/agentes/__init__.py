"""Dois agentes sobre o MCP do Lexai: Consulta (busca o processo) e Explicador (traduz para linguagem simples)."""
from .consulta import AgenteConsulta, FalhaNaConsulta
from .explicador import AgenteExplicador, Explicacao

__all__ = ["AgenteConsulta", "AgenteExplicador", "Explicacao", "FalhaNaConsulta"]
