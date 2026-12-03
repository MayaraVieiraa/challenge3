"""Anonimização de documentos processuais e divisão sem vazamento por processo (RNF01)."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from typing import Any

_REGRAS_PII: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("cpf", re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\bCPF\s*(?:n[ºo°.]*\s*)?:?\s*\d{11}\b", re.I), "[CPF]"),
    ("cnpj", re.compile(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b"), "[CNPJ]"),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    ("telefone", re.compile(r"(?:\+?55\s*)?(?:\(\d{2}\)|\b\d{2})\s*9?\d{4}[-\s]?\d{4}\b"), "[TELEFONE]"),
    ("cep", re.compile(r"\b\d{5}-\d{3}\b"), "[CEP]"),
    ("oab", re.compile(r"\bOAB[/\s-]*[A-Z]{2}\s*(?:n[ºo°.]*\s*)?\d{3,7}(?:-[A-Z])?\b", re.I), "[OAB]"),
    ("rg", re.compile(r"\bRG\s*(?:n[ºo°.]*\s*)?:?\s*[\d.\-Xx]{5,14}\b", re.I), "[RG]"),
    (
        "conta_bancaria",
        re.compile(r"\b(?:ag[êe]ncia|conta\s*(?:corrente|poupan[çc]a)?|pix)\s*:?\s*[\d.\-X]{3,20}\b", re.I),
        "[CONTA_BANCARIA]",
    ),
)

_MARCADORES_PESSOA = re.compile(
    r"(\b(?:RECLAMANTE|RECLAMADA|RECLAMADO|AUTOR|AUTORA|R[ÉE]U|TESTEMUNHA|ADVOGAD[OA]|PERIT[OA]|PREPOST[OA])\s*:\s*)"
    r"([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç'\- ]{2,80}?)(?=\s*(?:\(|,|\.|;|\n|$|-|CPF|CNPJ|OAB))",
    re.I,
)

_TERMOS_SAUDE = re.compile(
    r"\b(?:CID[-\s]*\d{1,2}[A-Z]?\d*(?:\.\d)?|atestado\s+m[ée]dico\s+de\s+[^\n.;]{3,50})\b",
    re.I,
)


def anonimizar_texto(texto: str) -> tuple[str, dict[str, int]]:
    """Remove dados pessoais/sensíveis e retorna `(texto_anonimizado, contagens_sem_pii)`."""
    if not texto:
        return "", {}
    contagens: Counter[str] = Counter()
    atual = texto

    for categoria, padrao, marcador in _REGRAS_PII:
        atual, qtd = padrao.subn(marcador, atual)
        if qtd:
            contagens[categoria] += qtd

    def _sub_pessoa(match: re.Match[str]) -> str:
        contagens["pessoa"] += 1
        return f"{match.group(1)}[PESSOA]"

    atual = _MARCADORES_PESSOA.sub(_sub_pessoa, atual)
    atual, qtd_saude = _TERMOS_SAUDE.subn("[DADO_SAUDE]", atual)
    if qtd_saude:
        contagens["saude"] += qtd_saude

    return atual, dict(contagens)


def dividir_por_processo(
    registros: list[dict[str, Any]],
    *,
    campo_processo: str = "processo_id",
    proporcoes: tuple[float, float, float] = (0.7, 0.15, 0.15),
    seed: int = 42,
) -> dict[str, list[dict[str, Any]]]:
    """Divide registros por `processo_id` de forma determinística, sem vazamento entre treino/validação/teste."""
    if abs(sum(proporcoes) - 1.0) > 1e-6:
        raise ValueError("As proporções devem somar 1.0.")
    por_processo: dict[str, list[dict[str, Any]]] = {}
    for reg in registros:
        pid = str(reg.get(campo_processo) or reg.get("id") or "")
        if not pid:
            raise ValueError("Registro sem processo_id nem id para agrupamento.")
        por_processo.setdefault(pid, []).append(reg)

    ordenados = sorted(
        por_processo.keys(),
        key=lambda p: hashlib.sha256(f"{seed}:{p}".encode()).hexdigest(),
    )
    n = len(ordenados)
    corte_treino = max(1, round(n * proporcoes[0])) if n >= 3 else n
    corte_val = corte_treino + (max(1, round(n * proporcoes[1])) if n >= 3 else 0)
    if n >= 3 and corte_val >= n:
        corte_val = n - 1
        corte_treino = min(corte_treino, corte_val - 1)

    divisoes: dict[str, list[dict[str, Any]]] = {"treino": [], "validacao": [], "teste": []}
    for idx, pid in enumerate(ordenados):
        destino = "treino" if idx < corte_treino else ("validacao" if idx < corte_val else "teste")
        divisoes[destino].extend(por_processo[pid])

    validar_sem_vazamento(divisoes, campo_processo=campo_processo)
    return divisoes


def validar_sem_vazamento(
    divisoes: dict[str, list[dict[str, Any]]],
    *,
    campo_processo: str = "processo_id",
) -> None:
    """Falha se o mesmo processo aparecer em mais de uma divisão."""
    vistos: dict[str, str] = {}
    for nome, itens in divisoes.items():
        for reg in itens:
            pid = str(reg.get(campo_processo) or reg.get("id") or "")
            if pid in vistos and vistos[pid] != nome:
                raise ValueError(f"Vazamento detectado: processo {pid} está em {vistos[pid]} e {nome}.")
            vistos[pid] = nome
