"""Leitura de catálogos RF05 (fases), RF08 (checklists) e glossário jurídico (RF07)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

PASTA_CORPUS = Path(__file__).resolve().parents[2] / "corpus"

GLOSSARIO_TRABALHISTA: dict[str, str] = {
    "dispositivo": "Parte final da sentença ou acórdão em que o juiz declara o que foi acolhido ou recusado.",
    "fundamentação": "Trecho em que o juiz explica os motivos e as provas usadas para decidir.",
    "procedente": "O pedido analisado foi aceito pelo juiz.",
    "improcedente": "O pedido analisado foi recusado pelo juiz.",
    "parcialmente procedente": "Parte do pedido foi aceita e outra parte foi recusada.",
    "súmula": "Resumo de entendimento repetido e consolidado por um tribunal (como o TST).",
    "oj": "Orientação Jurisprudencial: entendimento consolidado por seção especializada do TST.",
    "trânsito em julgado": "Momento em que a decisão não admite mais recurso e se torna definitiva.",
    "prescrição": "Prazo legal para cobrar direitos na Justiça do Trabalho (art. 7º, XXIX, da Constituição).",
}


def carregar_catalogo_fases(raiz_corpus: Path = PASTA_CORPUS) -> dict[str, Any]:
    caminho = raiz_corpus / "catalogo_fases.yml"
    return yaml.safe_load(caminho.read_text(encoding="utf-8"))


def carregar_checklists_provas(raiz_corpus: Path = PASTA_CORPUS) -> dict[str, Any]:
    caminho = raiz_corpus / "checklists_provas.yml"
    return yaml.safe_load(caminho.read_text(encoding="utf-8"))
