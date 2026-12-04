"""Verificador NLI (modelo: Eng. de ML; integração: Eng. de IA).

Cross-encoder NLI sobre (frase, trecho citado): sustenta | contradiz | nao_trata. Última barreira contra alucinação.
Candidato inicial: MoritzLaurer/mDeBERTa-v3-base-mnli-xnli (ou modelo registrado no MLflow com alias `em-uso`).
Inclui regras determinísticas de erro grave (inversão procedente/improcedente e aconselhamento imperativo).

Integração v3.6 (Davi): fica ao lado do módulo da main de mesmo nome sem `_v36`, que é o usado pelo worker.
"""
from __future__ import annotations

import os
import re
from typing import Any, Literal

from contratos import Explicacao, FraseAprovada, RespostaVerificada, TrechoEvidencia, Versoes

Veredito = Literal["sustenta", "contradiz", "nao_trata"]

MODELO_PADRAO_NLI = os.getenv(
    "LEXAI_VERIFICADOR_MODELO",
    "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7",
)

_PADROES_ACONSELHAMENTO = (
    re.compile(r"\bvoc[êe]\s+(?:deve|precisa|tem\s+que)\s+(?:recorrer|ingressar|processar|assinar|aceitar)\b", re.I),
    re.compile(
        r"\b(?:recorra|entre\s+com\s+(?:uma\s+)?a[çc][ãa]o|aju[íi]ze|n[ãa]o\s+assine|aceite\s+o\s+acordo)\b",
        re.I,
    ),
    re.compile(r"\brecomendo\s+que\s+voc[êe]\b", re.I),
)

_IMPROCEDENTE = re.compile(r"\bimprocedent(?:e|es)\b", re.I)
_PROCEDENTE = re.compile(r"(?<!im)\bprocedent(?:e|es)\b", re.I)
_INDEFERIDO = re.compile(r"\bindeferid[oa]s?\b", re.I)
_DEFERIDO = re.compile(r"(?<!in)\bdeferid[oa]s?\b", re.I)
_RE_MARCACAO_FONTE = re.compile(r"\s*\[Fontes?\s+[^\]]+\]")


def _limpar_frase_para_nli(frase: str) -> str:
    """Remove marcadores `[Fonte N]` e negrito markdown antes de enviar ao cross-encoder NLI."""
    sem_fonte = _RE_MARCACAO_FONTE.sub("", frase)
    sem_md = sem_fonte.replace("**", "").replace("*", "")
    return re.sub(r"\s+", " ", sem_md).strip()


def contem_aconselhamento(frase: str) -> bool:
    """Guarda de saída por frase: barra imperativos de aconselhamento sobre o caso."""
    return any(p.search(frase) for p in _PADROES_ACONSELHAMENTO)


def checar_regras_graves(frase: str, trecho: str) -> tuple[Veredito, float] | None:
    """Detecta contradições jurídicas determinísticas (ex.: inversão procedente/improcedente)."""
    f_imp, f_proc = bool(_IMPROCEDENTE.search(frase)), bool(_PROCEDENTE.search(frase))
    t_imp, t_proc = bool(_IMPROCEDENTE.search(trecho)), bool(_PROCEDENTE.search(trecho))
    if (f_proc and not f_imp and t_imp and not t_proc) or (f_imp and not f_proc and t_proc and not t_imp):
        return "contradiz", 1.0

    f_ind, f_def = bool(_INDEFERIDO.search(frase)), bool(_DEFERIDO.search(frase))
    t_ind, t_def = bool(_INDEFERIDO.search(trecho)), bool(_DEFERIDO.search(trecho))
    if (f_def and not f_ind and t_ind and not t_def) or (f_ind and not f_def and t_def and not t_ind):
        return "contradiz", 1.0

    # Percentuais distintos quando frase e trecho citam exatamente um percentual cada
    pcts_f = set(re.findall(r"\b(\d+(?:[.,]\d+)?)\s*%", frase))
    pcts_t = set(re.findall(r"\b(\d+(?:[.,]\d+)?)\s*%", trecho))
    if pcts_f and pcts_t and pcts_f.isdisjoint(pcts_t):
        return "contradiz", 1.0

    return None


def _mapear_rotulo_nli(rotulo: str) -> Veredito:
    r = rotulo.strip().lower()
    if "entail" in r or r in ("sustenta", "label_0") and "contrad" not in r:
        if r == "label_0":
            return "sustenta"
        if "entail" in r or r == "sustenta":
            return "sustenta"
    if "contrad" in r or r == "contradiz":
        return "contradiz"
    return "nao_trata"


class VerificadorNLI:
    """Wrapper para cross-encoder NLI sobre pares (premissa=trecho, hipótese=frase)."""

    def __init__(
        self, modelo_nome: str = MODELO_PADRAO_NLI, *, pipeline_nli: Any = None, device: str | int = -1
    ) -> None:
        self.modelo_nome = modelo_nome
        self._device = device
        self._pipeline = pipeline_nli
        self.versao = os.getenv("LEXAI_VERIFICADOR_VERSAO", "nli-v1")

    def _carregar(self) -> Any:
        if self._pipeline is not None:
            return self._pipeline
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(self.modelo_nome, local_files_only=True)
        model = AutoModelForSequenceClassification.from_pretrained(self.modelo_nome, local_files_only=True)
        model.eval()
        self._pipeline = (tokenizer, model, torch)
        return self._pipeline

    def prever_nli(self, frase: str, trecho: str) -> tuple[Veredito, float]:
        carregado = self._carregar()
        if callable(carregado):
            res = carregado(frase, trecho)
            if isinstance(res, tuple) and len(res) == 2:
                return _mapear_rotulo_nli(str(res[0])), float(res[1])
            raise ValueError("Saída inválida do verificador injetado.")

        tokenizer, model, torch = carregado
        frase_limpa = _limpar_frase_para_nli(frase) or frase
        inputs = tokenizer(trecho, frase_limpa, truncation=True, max_length=512, return_tensors="pt")
        with torch.no_grad():
            logits = model(**inputs).logits[0]
            probs = torch.softmax(logits, dim=-1).tolist()
        id2label = getattr(model.config, "id2label", {}) or {0: "entailment", 1: "neutral", 2: "contradiction"}
        melhor_idx = max(range(len(probs)), key=lambda i: probs[i])
        rotulo_raw = str(id2label.get(melhor_idx, id2label.get(str(melhor_idx), "neutral")))
        return _mapear_rotulo_nli(rotulo_raw), float(probs[melhor_idx])

    def verificar(self, frase: str, trecho: str) -> tuple[Veredito, float]:
        if not frase.strip() or not trecho.strip():
            return "nao_trata", 0.0
        regra = checar_regras_graves(frase, trecho)
        if regra is not None:
            return regra
        return self.prever_nli(frase, trecho)


_VERIFICADOR_PADRAO: VerificadorNLI | None = None


def verificar(frase: str, trecho: str, *, verificador: VerificadorNLI | Any = None) -> tuple[Veredito, float]:
    """Verifica se `trecho` sustenta, contradiz ou não trata de `frase`."""
    global _VERIFICADOR_PADRAO
    if verificador is not None:
        return verificador.verificar(frase, trecho)
    if _VERIFICADOR_PADRAO is None:
        _VERIFICADOR_PADRAO = VerificadorNLI()
    return _VERIFICADOR_PADRAO.verificar(frase, trecho)


def verificar_explicacao(
    explicacao: Explicacao,
    trechos_por_id: dict[str, TrechoEvidencia],
    *,
    verificador: VerificadorNLI | Any = None,
    limiar_sustenta: float = 0.5,
    versoes: Versoes | None = None,
) -> RespostaVerificada:
    """Confere frase a frase uma `Explicacao` antes de liberar ao usuário (último portão)."""
    aprovadas: list[FraseAprovada] = []
    avisos: list[str] = []
    reprovadas = 0
    aconselhamentos = 0

    for fg in explicacao.frases:
        if contem_aconselhamento(fg.texto):
            reprovadas += 1
            aconselhamentos += 1
            continue

        trecho_escolhido: TrechoEvidencia | None = None
        contradicao_direta = False

        if fg.trecho_id and fg.trecho_id in trechos_por_id:
            candidato_inicial = trechos_por_id[fg.trecho_id]
            veredito, conf = verificar(fg.texto, candidato_inicial.texto, verificador=verificador)
            if veredito == "contradiz":
                contradicao_direta = True
            elif veredito == "sustenta" and conf >= limiar_sustenta:
                trecho_escolhido = candidato_inicial

        if trecho_escolhido is None and not contradicao_direta and trechos_por_id:
            melhor_conf = -1.0
            for t in trechos_por_id.values():
                if checar_regras_graves(fg.texto, t.texto) is not None:
                    trecho_escolhido = None
                    contradicao_direta = True
                    break
                if t.id == fg.trecho_id:
                    continue
                v_alt, c_alt = verificar(fg.texto, t.texto, verificador=verificador)
                if v_alt == "sustenta" and c_alt >= limiar_sustenta and c_alt > melhor_conf:
                    melhor_conf = c_alt
                    trecho_escolhido = t

        if contradicao_direta or trecho_escolhido is None:
            reprovadas += 1
            continue

        aprovadas.append(
            FraseAprovada(
                ordem=len(aprovadas),
                texto=fg.texto,
                trecho_id=trecho_escolhido.id,
                fonte=trecho_escolhido.fonte,
                veredito="sustenta",
            )
        )

    if aconselhamentos:
        avisos.append("Trecho com tom de aconselhamento jurídico foi bloqueado pela guarda de saída.")
    if reprovadas and not aprovadas:
        avisos.append("Nenhuma frase atingiu suporte seguro nas fontes; confira os trechos literais.")
    elif reprovadas:
        avisos.append(f"{reprovadas} frase(s) sem suporte direto foram removidas pelo verificador.")

    versoes_final = versoes or Versoes(
        modelos={"llm": explicacao.modelo_llm, "verificador": getattr(verificador, "versao", "nli-v1")},
        prompt=explicacao.prompt_id,
    )
    return RespostaVerificada(
        tarefa_id=explicacao.tarefa_id,
        frases=aprovadas,
        avisos=avisos,
        versoes=versoes_final,
    )
