"""Regras que só valem para uma categoria profissional (banco, jornal, ferrovia, trabalho doméstico...).

O prompt já pede para preferir a regra geral, mas a LLM generaliza ("a empresa jornalística" vira "a empresa") e o
verificador aprova. Por isso o trecho de categoria só vira evidência quando a pergunta ou o documento da pessoa fala
dela, ou quando o artigo é pedido pelo número. Lista por regra, auditável; a Curadoria revisa (etiqueta
`revisao-juridica`).
"""
from __future__ import annotations

import re
import unicodedata

from contratos import TrechoEvidencia

# Capítulo das normas especiais da CLT (Título III) e aprendizagem: faixa de artigos -> como a categoria é mencionada.
FAIXAS_CLT = (
    ((224, 226), r"\bbanc(o|os|ari[ao]s?)\b|caixa economica"),
    ((227, 231), r"telefon|telegraf|telemarketing"),
    ((232, 233), r"\bmusic"),
    ((234, 235), r"cinema"),
    ((236, 247), r"ferrovi"),
    ((248, 252), r"maritim|tripulante|embarcad|\bnavio"),
    ((253, 253), r"frigorific|camaras? fri"),
    ((293, 301), r"subsolo|\bminas? de\b|\bem minas\b|mineracao|mineiros?\b"),
    ((302, 316), r"jornalis"),
    ((317, 324), r"professor|magisterio|docente"),
    ((325, 350), r"\bquimic[ao]s?\b"),
    ((428, 433), r"aprendi"),
)
MOTORISTA = r"motorista|caminhoneir|rodoviari"  # arts. 235-A a 235-H
NORMAS_DE_CATEGORIA = (
    ("LC 150/2015", r"domestic|\bbaba\b|cuidador|caseir|diarista"),
    ("Lei 5.889/1973", r"\brural|\bfazenda|lavoura|\bsafra|agricol"),
    ("Lei 11.788/2008", r"estagi"),
    ("Lei 6.019/1974", r"temporari|terceiriz"),
)
_ARTIGO_CLT = re.compile(r"^CLT, Art\. (\d+)[º°o]?(-[A-Z])?")


def _norm(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def mencao_exigida(trecho: TrechoEvidencia) -> str | None:
    """Padrão que o contexto precisa conter para o trecho valer; None para regra geral."""
    if trecho.tipo_fonte != "lei":
        return None
    for norma, padrao in NORMAS_DE_CATEGORIA:
        if trecho.fonte.startswith(norma):
            return padrao
    m = _ARTIGO_CLT.match(trecho.fonte)
    if m is None:
        return None
    numero = int(m.group(1))
    if numero == 235 and m.group(2):
        return MOTORISTA
    return next((padrao for (ini, fim), padrao in FAIXAS_CLT if ini <= numero <= fim), None)


def aplicavel(trecho: TrechoEvidencia, contexto: str) -> bool:
    padrao = mencao_exigida(trecho)
    if padrao is None:
        return True
    texto = _norm(contexto)
    m = _ARTIGO_CLT.match(trecho.fonte)
    if m and re.search(rf"\bart(igo|\.)?s?\s*{m.group(1)}{(m.group(2) or '').lower()}(?![\w-])", texto):
        return True  # a pessoa pediu o artigo pelo número
    return re.search(padrao, texto) is not None
