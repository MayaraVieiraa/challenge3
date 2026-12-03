"""Catálogo de fases (RF05) e checklists (RF08): o que costuma vir depois e que provas costumam aparecer.

É conteúdo fixo, revisado pela Curadoria, e não sai da LLM (princípio 3 do manual: o que tem resposta certa não é
gerado). Cada frase vira um evento `frase` com o texto **literal** da fonte ao lado: artigo da base de legislação ou
súmula do recorte de jurisprudência. Toda frase passa pelas mesmas regras de saída da Validação (sem conselho, sem
número fora do trecho) antes de sair; o teste `tests/worker/test_catalogo.py` garante isso para o catálogo inteiro.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from contratos import Classificacao
from contratos.eventos import Frase

RAIZ = Path(__file__).resolve().parents[2]
PASTA = RAIZ / "corpus" / "catalogo"
LEGISLACAO = RAIZ / "dados" / "processed" / "legislacao" / "legislacao_artigos_completos.json"
JURISPRUDENCIA = RAIZ / "corpus" / "jurisprudencia" / "recorte_demo.jsonl"

AVISO_REVISAO = ("Os próximos passos e a lista de provas são informação geral, ainda em revisão jurídica: não dizem "
                 "o que fazer no seu caso. Para isso, procure um advogado, a Defensoria Pública, o sindicato ou o setor "
                 "de atermação da Justiça do Trabalho.")
AVISO_APROVADO = ("Os próximos passos e a lista de provas são informação geral e não dizem o que fazer no seu caso. "
                  "Para isso, procure um advogado, a Defensoria Pública, o sindicato ou o setor de atermação da "
                  "Justiça do Trabalho.")


@dataclass(frozen=True)
class Fonte:
    id: str
    nome: str
    texto: str


def _limpo(texto: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"#+\s*|\*\*", "", texto)).strip()


@lru_cache(maxsize=1)
def _artigos_clt() -> dict[str, dict]:
    artigos = {}
    for a in json.loads(LEGISLACAO.read_text(encoding="utf-8")):
        if "Del5452" not in a.get("source", ""):
            continue
        m = re.match(r"Art\.\s*([\d.]+(?:-[A-Z])?)", a["identificador_artigo"])
        if m:
            artigos.setdefault(m.group(1).replace(".", ""), a)
    return artigos


@lru_cache(maxsize=1)
def _sumulas() -> dict[str, dict]:
    return {json.loads(linha)["id"]: json.loads(linha)
            for linha in JURISPRUDENCIA.read_text(encoding="utf-8").splitlines() if linha.strip()}


def resolver(fonte: dict) -> Fonte:
    """{clt: "895"} ou {sumula: "425"} -> texto literal. KeyError se a fonte não existir na base (o teste pega)."""
    if "clt" in fonte:
        a = _artigos_clt()[str(fonte["clt"])]
        return Fonte(id=f"lei:clt:{fonte['clt']}", nome=f"CLT, Art. {fonte['clt']}", texto=_limpo(a["texto_artigo_completo"]))
    if "sumula" in fonte:
        s = _sumulas()[f"tst-sum-{fonte['sumula']}"]
        return Fonte(id=s["id"], nome=s["fonte"], texto=s["texto"])
    raise KeyError(f"fonte sem tipo conhecido: {fonte}")


@lru_cache(maxsize=1)
def carregar() -> tuple[dict, dict]:
    fases = yaml.safe_load((PASTA / "fases.yml").read_text(encoding="utf-8"))
    checklists = yaml.safe_load((PASTA / "checklists.yml").read_text(encoding="utf-8"))
    return fases, checklists


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def itens(classificacao: Classificacao) -> list[tuple[str, dict]]:
    """(texto, fonte) dos próximos passos do tipo do documento e das provas dos pedidos, sem repetir."""
    fases, checklists = carregar()
    saida: list[tuple[str, dict]] = []
    tipo = fases["tipos"].get(classificacao.tipo_documento or "")
    if tipo and not classificacao.abstencao:
        saida += [(p["texto"], p["fonte"]) for p in tipo["passos"]]
    pedidos = " | ".join(_sem_acento(p.pedido) for p in classificacao.pedidos)
    if pedidos:
        for item in checklists["pedidos"]:
            if item["termos"] == ["*"] or any(_sem_acento(t) in pedidos for t in item["termos"]):
                saida.append((item["texto"], item["fonte"]))
    vistos, unicos = set(), []
    for texto, fonte in saida:
        if texto not in vistos:
            vistos.add(texto)
            unicos.append((texto, fonte))
    return unicos


def aprovado() -> bool:
    fases, checklists = carregar()
    return bool(fases.get("aprovado")) and bool(checklists.get("aprovado"))


def versao() -> str:
    fases, checklists = carregar()
    return f"fases:{fases['versao']};checklists:{checklists['versao']}{'' if aprovado() else ';em-revisao'}"


def frases(classificacao: Classificacao, inicio: int = 0) -> list[Frase]:
    """Frases do catálogo para este documento, numeradas a partir de `inicio`, já conferidas pelas regras de saída."""
    from .agentes.validacao import motivo_por_regra

    saida: list[Frase] = []
    for texto, ref in itens(classificacao):
        fonte = resolver(ref)
        if motivo_por_regra(texto, fonte.texto, limiar_lexical=0) is None:
            saida.append(Frase(ordem=inicio + len(saida), texto=texto, trecho_id=fonte.id,
                               trecho_texto=fonte.texto[:1500], fonte=fonte.nome))
    return saida
