"""Extrator de campos e resultados por pedido (baseline determinístico com confiança calibrada)."""
from __future__ import annotations

import re

from contratos import Campo, ResultadoPedido, Segmentos

_RE_PROCESSO = re.compile(r"\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b")
_RE_VALOR_CAUSA = re.compile(
    r"(?:valor\s+da\s+causa|condeno\s+em|arbitro\s+à\s+condenação)\s*(?:de\s*)?(R\$\s*[\d.,]+)",
    re.I,
)
_RE_DATA_AUDIENCIA = re.compile(r"audi[êe]ncia[^.\n]{0,40}?(\d{2}/\d{2}/\d{4})", re.I)
_RE_DATA_SENTENCA = re.compile(r"(?:senten[çc]a|publicad[oa]|julgad[oa])[^.\n]{0,40}?(\d{2}/\d{2}/\d{4})", re.I)
_RE_RECLAMANTE = re.compile(r"RECLAMANTE\s*:\s*([^\n.;]+)", re.I)
_RE_RECLAMADA = re.compile(r"RECLAMAD[OA]\s*:\s*([^\n.;]+)", re.I)

_RE_PEDIDOS_LINHA = re.compile(
    r"(?:horas?\s+extras?|adicional\s+noturno|insalubridade|periculosidade|f[ée]rias|13[ºo°]\s*sal[áa]rio|"
    r"aviso\s+pr[ée]vio|fgts|danos?\s+morais?|rescis[ãa]o\s+indireta|v[íi]nculo\s+empregat[íi]cio)",
    re.I,
)


def extrair_campos(segmentos: Segmentos) -> list[Campo]:
    """Extrai campos estruturados dos trechos sem adivinhar (`None` quando ausente ou confiança baixa)."""
    padroes: list[tuple[str, re.Pattern[str], float]] = [
        ("numero_processo", _RE_PROCESSO, 0.98),
        ("valor_causa", _RE_VALOR_CAUSA, 0.85),
        ("data_audiencia", _RE_DATA_AUDIENCIA, 0.85),
        ("data_sentenca", _RE_DATA_SENTENCA, 0.82),
        ("reclamante", _RE_RECLAMANTE, 0.88),
        ("reclamada", _RE_RECLAMADA, 0.88),
    ]
    encontrados: dict[str, Campo] = {}
    for trecho in segmentos.trechos:
        for nome, padrao, conf in padroes:
            if nome in encontrados:
                continue
            m = padrao.search(trecho.texto)
            if m:
                valor = m.group(1 if m.lastindex else 0).strip()
                encontrados[nome] = Campo(nome=nome, valor=valor, confianca=conf, trecho_id=trecho.id)

    for nome, _, _ in padroes:
        if nome not in encontrados:
            encontrados[nome] = Campo(nome=nome, valor=None, confianca=0.0, trecho_id=None)

    return [encontrados[nome] for nome, _, _ in padroes]


def extrair_resultados_pedidos(segmentos: Segmentos) -> list[ResultadoPedido]:
    """Extrai pedidos e resultado explícito principalmente a partir do dispositivo."""
    alvos = [t for t in segmentos.trechos if t.parte == "dispositivo"] or segmentos.trechos
    resultados: list[ResultadoPedido] = []
    vistos: set[str] = set()

    for trecho in alvos:
        texto = trecho.texto
        low = texto.lower()
        if "parcialmente procedente" in low or "procedente em parte" in low:
            res = "parcialmente_procedente"
            conf = 0.88
        elif "improcedente" in low or "indefiro" in low:
            res = "improcedente"
            conf = 0.88
        elif "procedente" in low or "defiro" in low or "condeno" in low:
            res = "procedente"
            conf = 0.85
        else:
            res = "nao_identificado"
            conf = 0.30

        for m in _RE_PEDIDOS_LINHA.finditer(texto):
            pedido = re.sub(r"\s+", " ", m.group(0).strip().lower())
            if pedido in vistos:
                continue
            vistos.add(pedido)
            resultados.append(ResultadoPedido(pedido=pedido, resultado=res, confianca=conf, trecho_id=trecho.id))  # type: ignore[arg-type]

    return resultados
