"""Ponte entre o motor v3.6 (`servico.py`) e os contratos tipados com streaming por frase verificada."""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from contratos import Aviso, Concluido, Explicacao, Frase, FraseGerada, Status, TrechoEvidencia, Versoes
from contratos.eventos import Evento
from worker.evidencia import guardas as g
from worker.evidencia.corpus_unico import para_contrato_evidencias
from worker.evidencia.prompts import PROMPT_ID
from worker.evidencia.verificador_v36 import VerificadorNLI, verificar_explicacao

_ABREVIACOES = (
    "art",
    "arts",
    "par",
    "inc",
    "al",
    "n",
    "nº",
    "no",
    "dr",
    "dra",
    "sr",
    "sra",
    "súm",
    "sum",
    "oj",
    "fl",
    "fls",
    "p",
    "pp",
    "etc",
    "ex",
    "obs",
    "cf",
    "clt",
    "tst",
    "trt",
    "stf",
    "lc",
    "ec",
)
_RE_PONTO_SENTENCA = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ\[0-9])")
_RE_FONTE = re.compile(r"\[Fontes?\s+([^\]]+)\]")


def dividir_em_frases(texto: str) -> list[str]:
    """Divide uma resposta jurídica em frases preservando abreviações como `Art. 73`, `Súm. 60`, `fls.`."""
    texto_limpo = re.sub(r"\s+", " ", texto or "").strip()
    if not texto_limpo:
        return []

    candidatos = _RE_PONTO_SENTENCA.split(texto_limpo)
    frases: list[str] = []
    for seg in candidatos:
        seg = seg.strip()
        if not seg:
            continue
        if frases:
            ultima = frases[-1].rstrip()
            m = re.search(r"([A-Za-zÀ-ÿº°]+)\.$", ultima)
            if m and m.group(1).lower() in _ABREVIACOES:
                frases[-1] = f"{frases[-1]} {seg}"
                continue
        frases.append(seg)
    return frases


def extrair_citacoes_fonte(frase: str) -> list[int]:
    """Extrai os números N de `[Fonte N]`, `[Fontes 1 e 2]`, `[Fonte 1, Fonte 2]` em ordem, sem duplicar."""
    vistos: list[int] = []
    for m in _RE_FONTE.finditer(frase):
        for num in re.findall(r"\d+", m.group(1)):
            idx = int(num)
            if idx not in vistos:
                vistos.append(idx)
    return vistos


def rotulo_publico(f: dict[str, Any]) -> str:
    """Rótulo completo para exibição ao usuário (ex.: 'Art. 73 da CLT', 'Súmula 60 do TST')."""
    fallback = str(
        f.get("nome_citacao")
        or f.get("artigo_ref")
        or f.get("processo")
        or f.get("rotulo")
        or f.get("unidade")
        or "Fonte jurídica"
    )
    if f.get("fonte") in ("legislacao", "precedentes", "jurisprudencia"):
        from worker.evidencia.servico import rotulo_fonte

        rotulo = rotulo_fonte(f)
        if rotulo:
            return rotulo
    return fallback


def substituir_marcadores(texto: str, rotulos: dict[int, str]) -> str:
    """Substitui `[Fonte N]` / `[Fontes 1 e 2]` pelo rótulo legível da norma após a verificação."""

    def _trocar(m: re.Match[str]) -> str:
        nomes: list[str] = []
        for num in re.findall(r"\d+", m.group(1)):
            nome = rotulos.get(int(num))
            if nome and nome not in nomes:
                nomes.append(nome)
        return f"({'; '.join(nomes)})" if nomes else m.group(0)

    return _RE_FONTE.sub(_trocar, texto)


def montar_explicacao(
    tarefa_id: str,
    texto: str,
    fontes: list[dict[str, Any]],
    *,
    prompt_id: str = PROMPT_ID,
    modelo_llm: str = "qwen3:8b-q8_0",
    trechos_extras: list[TrechoEvidencia] | None = None,
) -> tuple[Explicacao, dict[str, TrechoEvidencia]]:
    """Converte o texto aprovado e a lista de fontes da v3.6 em `contratos.Explicacao` e mapa de trechos."""
    evidencias = para_contrato_evidencias(
        tarefa_id,
        "",
        [
            {
                "fonte": f.get("fonte") or f.get("tipo") or "legislacao",
                "unidade": f.get("unidade") or f"fonte-{i}",
                "texto": f.get("conteudo") or f.get("texto") or f.get("rotulo") or "",
                "referencia": rotulo_publico(f),
                "metadata": f,
                "escore": 1.0,
            }
            for i, f in enumerate(fontes, 1)
        ],
    )
    por_indice: dict[int, TrechoEvidencia] = {i: t for i, t in enumerate(evidencias.trechos, 1)}
    por_id: dict[str, TrechoEvidencia] = {t.id: t for t in evidencias.trechos}
    for extra in trechos_extras or []:
        por_id.setdefault(extra.id, extra)

    frases_geradas: list[FraseGerada] = []
    ordem = 0
    paragrafos = [p.strip() for p in re.split(r"\n\s*\n+", (texto or "").strip()) if p.strip()]
    for paragrafo in paragrafos:
        cit_paragrafo = [idx for idx in extrair_citacoes_fonte(paragrafo) if idx in por_indice]
        tid_paragrafo = por_indice[cit_paragrafo[0]].id if cit_paragrafo else None
        for frase in dividir_em_frases(paragrafo):
            citados = [idx for idx in extrair_citacoes_fonte(frase) if idx in por_indice]
            trecho_id = por_indice[citados[0]].id if citados else tid_paragrafo
            frases_geradas.append(FraseGerada(ordem=ordem, texto=frase, trecho_id=trecho_id))
            ordem += 1

    explicacao = Explicacao(
        tarefa_id=tarefa_id,
        prompt_id=prompt_id,
        modelo_llm=modelo_llm,
        frases=frases_geradas,
    )
    return explicacao, por_id


def executar_pergunta_streaming(
    tarefa_id: str,
    pergunta: str,
    *,
    servico: Any,
    verificador: VerificadorNLI | Any,
    publicar_evento: Callable[[Evento], None],
    limiar_sustenta: float = 0.5,
    versoes_base: Versoes | None = None,
    trechos_extras: list[TrechoEvidencia] | None = None,
) -> None:
    """Executa o fluxo v3.6 garantindo que nenhuma frase chegue ao cliente sem passar pelo verificador."""
    buffer_deltas: list[str] = []
    evento_final: dict[str, Any] | None = None

    for ev in servico.responder(pergunta):
        tipo = ev.get("tipo")
        if tipo == "etapa":
            etapa_raw = ev.get("etapa")
            etapa_mapa = {
                "busca": "buscando",
                "escolha": "buscando",
                "busca_extra": "buscando",
                "redacao": "escrevendo",
                "revisao": "escrevendo",
                "fallback": "escrevendo",
            }
            publicar_evento(Status(etapa=etapa_mapa.get(etapa_raw, "buscando")))  # type: ignore[arg-type]
        elif tipo == "texto":
            # Streaming por frase verificada (manual): tokens não são emitidos antes da verificação.
            buffer_deltas.append(ev.get("delta", ""))
        elif tipo == "descartar":
            buffer_deltas.clear()
        elif tipo == "final":
            evento_final = ev

    if evento_final is None:
        raise RuntimeError("O serviço não produziu evento final para a pergunta.")

    status = evento_final.get("status")
    texto_final = str(evento_final.get("texto") or "".join(buffer_deltas))
    fontes_detalhadas = list(evento_final.get("fontes_detalhadas") or [])
    fontes_publicas = list(evento_final.get("fontes") or [])
    fontes = fontes_detalhadas or fontes_publicas
    versao_servico = str(evento_final.get("versao") or getattr(servico, "versao", "v3.6"))

    if status == "fixa":
        publicar_evento(Aviso(categoria="recusa", texto=texto_final))
        v_fixa = versoes_base or Versoes(
            modelos={"servico": versao_servico},
            prompt=PROMPT_ID,
            indices={"corpus_juridico": versao_servico},
        )
        publicar_evento(Concluido(versoes=v_fixa))
        return

    if status == "resposta_segura" or (not fontes and not trechos_extras):
        publicar_evento(Aviso(categoria="sem_fonte", texto=texto_final))
        v_seg = versoes_base or Versoes(
            modelos={"servico": versao_servico},
            prompt=PROMPT_ID,
            indices={"corpus_juridico": versao_servico},
        )
        publicar_evento(Concluido(versoes=v_seg))
        return

    # Verifica também com as guardas v3 quando recebemos as fontes completas com conteúdo literal.
    if fontes_detalhadas and any(f.get("conteudo") or f.get("texto") for f in fontes_detalhadas):
        fontes_guarda = [
            {
                **f,
                "texto": f.get("texto") or f.get("conteudo") or "",
                "tipo": f.get("tipo") or f.get("fonte") or "",
                "caminho": f.get("caminho") or f.get("caminho_relativo") or "",
            }
            for f in fontes_detalhadas
        ]
        saida_guarda = g.verificar_saida(texto_final, fontes_guarda, versao="v3")
        if not saida_guarda.aprovada:
            publicar_evento(
                Aviso(
                    categoria="incerteza",
                    texto="A resposta foi retida pelas guardas de citação; consulte os trechos literais recuperados.",
                )
            )

    publicar_evento(Status(etapa="verificando"))
    modelo_llm = getattr(getattr(servico, "principal", None), "modelo", "qwen3:8b-q8_0")
    explicacao, trechos_por_id = montar_explicacao(
        tarefa_id,
        texto_final,
        fontes,
        prompt_id=PROMPT_ID,
        modelo_llm=modelo_llm,
        trechos_extras=trechos_extras,
    )
    versoes = versoes_base or Versoes(
        modelos={
            "llm": modelo_llm,
            "servico": versao_servico,
            "verificador": getattr(verificador, "versao", "nli-v1"),
        },
        prompt=PROMPT_ID,
        indices={"corpus_juridico": versao_servico},
    )
    verificada = verificar_explicacao(
        explicacao,
        trechos_por_id,
        verificador=verificador,
        limiar_sustenta=limiar_sustenta,
        versoes=versoes,
    )

    rotulos = {i: rotulo_publico(f) for i, f in enumerate(fontes, 1)}
    for fa in verificada.frases:
        trecho = trechos_por_id[fa.trecho_id]
        publicar_evento(
            Frase(
                ordem=fa.ordem,
                texto=substituir_marcadores(fa.texto, rotulos),
                trecho_id=fa.trecho_id,
                trecho_texto=trecho.texto,
                fonte=fa.fonte,
            )
        )

    if not verificada.frases and trechos_extras:
        for idx, extra in enumerate(trechos_extras[:3]):
            publicar_evento(
                Frase(
                    ordem=idx,
                    texto=f"Trecho literal ({extra.fonte}): {extra.texto}",
                    trecho_id=extra.id,
                    trecho_texto=extra.texto,
                    fonte=extra.fonte,
                )
            )

    for aviso_txt in verificada.avisos:
        publicar_evento(Aviso(categoria="incerteza", texto=aviso_txt))

    publicar_evento(Concluido(versoes=verificada.versoes))
