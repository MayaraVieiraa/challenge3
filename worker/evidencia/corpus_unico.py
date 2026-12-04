"""Recuperação unificada no índice `corpus_juridico` e `trechos_usuario` (Decisão 0001).

Substitui os três schemas separados (`lex_clt`, `lex_jurisprudencia`, `lex_precedentes`) por uma única tabela
`corpus_juridico` com filtro por `tipo_fonte`, `estado = 'em_uso'`, `vigencia_fim` e busca lexical nativa via coluna
`tsv` (`tsvector` em português), mantendo exatamente o formato de saída de `Recuperador.buscar()`.
"""
from __future__ import annotations

import time
from datetime import date
from typing import Any

import numpy as np

from contratos import Evidencias, Segmentos, TrechoEvidencia
from worker.evidencia.recuperador import (
    Configuracao,
    alerta_lei_posterior,
    rrf,
    selecionar_uniao,
    texto_precedente,
)
from worker.evidencia.sinonimos import expandir

MAPA_TIPOS_FONTE: dict[str, tuple[str, ...]] = {
    "legislacao": ("lei",),
    "jurisprudencia": ("ementa",),
    "precedentes": ("sumula", "oj", "tema_repetitivo"),
}

MAPA_TIPO_INVERSO: dict[str, str] = {
    "lei": "legislacao",
    "ementa": "jurisprudencia",
    "sumula": "precedentes",
    "oj": "precedentes",
    "tema_repetitivo": "precedentes",
}

MAPA_TIPO_CONTRATO: dict[str, str] = {
    "lei": "lei",
    "sumula": "sumula",
    "oj": "oj",
    "tema_repetitivo": "sumula",
    "ementa": "ementa",
}


class RecuperadorCorpusUnico:
    """Recuperador híbrido sobre a tabela única `corpus_juridico` (Decisão 0001)."""

    def __init__(self, conexao: Any, encoder: Any = None, reranker: Any = None) -> None:
        self.conexao = conexao
        self.encoder = encoder
        self.reranker = reranker
        self._max_length_original = getattr(reranker, "max_length", 512) if reranker is not None else 512

    def vetor(self, pergunta: str) -> np.ndarray:
        if self.encoder is None:
            raise RuntimeError("Encoder de embeddings não configurado no recuperador.")
        v = self.encoder.encode(
            [pergunta], normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
        )[0]
        return np.asarray(v, dtype=np.float32)

    @staticmethod
    def _tipos(fonte: str) -> list[str]:
        if fonte not in MAPA_TIPOS_FONTE:
            raise ValueError(f"Fonte jurídica desconhecida: {fonte!r}")
        return list(MAPA_TIPOS_FONTE[fonte])

    def semantica(self, fonte: str, vetor: np.ndarray, k: int) -> list[str]:
        tipos = self._tipos(fonte)
        sql = (
            "SELECT id FROM corpus_juridico "
            "WHERE estado = 'em_uso' AND tipo_fonte = ANY(%s) "
            "AND (vigencia_fim IS NULL OR vigencia_fim >= CURRENT_DATE) "
            "ORDER BY embedding <=> %s, id LIMIT %s"
        )
        return [r[0] for r in self.conexao.execute(sql, (tipos, vetor, k)).fetchall()]

    def lexical(self, fonte: str, pergunta: str, k: int) -> list[str]:
        tipos = self._tipos(fonte)
        sql = (
            "SELECT id FROM corpus_juridico, websearch_to_tsquery('portuguese', %s) AS q "
            "WHERE estado = 'em_uso' AND tipo_fonte = ANY(%s) "
            "AND (vigencia_fim IS NULL OR vigencia_fim >= CURRENT_DATE) "
            "AND tsv @@ q "
            "ORDER BY ts_rank_cd(tsv, q, 32) DESC, id LIMIT %s"
        )
        try:
            return [r[0] for r in self.conexao.execute(sql, (pergunta, tipos, k)).fetchall()]
        except Exception:
            sql_fallback = (
                "SELECT id FROM corpus_juridico, plainto_tsquery('portuguese', %s) AS q "
                "WHERE estado = 'em_uso' AND tipo_fonte = ANY(%s) "
                "AND (vigencia_fim IS NULL OR vigencia_fim >= CURRENT_DATE) "
                "AND tsv @@ q "
                "ORDER BY ts_rank_cd(tsv, q, 32) DESC, id LIMIT %s"
            )
            return [r[0] for r in self.conexao.execute(sql_fallback, (pergunta, tipos, k)).fetchall()]

    def buscar_fonte(
        self, fonte: str, pergunta: str, config: Configuracao, vetor: np.ndarray | None = None
    ) -> list[dict]:
        listas: list[list[str]] = []
        if config.usar_semantica:
            v = vetor if vetor is not None else self.vetor(pergunta)
            listas.append(self.semantica(fonte, v, config.candidatos_por_busca))
        if config.usar_lexical:
            listas.append(self.lexical(fonte, pergunta, config.candidatos_por_busca))
        ordem, escores = rrf(listas)
        return [dict(fonte=fonte, chunk_id=c, rrf=escores[c]) for c in ordem]

    def candidatos_fonte(
        self, fonte: str, pergunta: str, config: Configuracao, vetor: np.ndarray | None = None
    ) -> list[dict]:
        if fonte not in config.uniao_reranker:
            return self.buscar_fonte(fonte, pergunta, config, vetor)[: config.cota_por_fonte]
        v = vetor if vetor is not None else (self.vetor(pergunta) if config.usar_semantica else None)
        sem = self.semantica(fonte, v, config.candidatos_por_busca) if config.usar_semantica and v is not None else []
        lex = self.lexical(fonte, pergunta, config.candidatos_por_busca) if config.usar_lexical else []
        _, escores = rrf([lst for lst in (sem, lex) if lst])
        selecionados = selecionar_uniao(sem, lex, config.cota_por_fonte, escores)
        return [dict(fonte=fonte, chunk_id=c, rrf=escores[c]) for c in selecionados]

    def conteudo(self, candidatos: list[dict]) -> list[dict]:
        ids = [c["chunk_id"] for c in candidatos]
        if not ids:
            return []
        sql = (
            "SELECT id, unidade_id, tipo_fonte, fonte, referencia, versao, "
            "vigencia_inicio, vigencia_fim, texto, texto_entrega, metadata "
            "FROM corpus_juridico WHERE estado = 'em_uso' AND id = ANY(%s)"
        )
        linhas = self.conexao.execute(sql, (ids,)).fetchall()
        por_id: dict[str, dict[str, Any]] = {}
        for row in linhas:
            cid, uid, tipo_fonte, origem_fonte, ref, versao, vig_ini, vig_fim, texto, texto_ent, meta = row
            meta_dict = dict(meta or {})
            meta_dict.setdefault("fonte_origem", origem_fonte)
            meta_dict.setdefault("referencia", ref)
            por_id[cid] = dict(
                unidade=uid or cid,
                tipo_fonte=tipo_fonte,
                origem_fonte=origem_fonte,
                referencia=ref,
                versao=versao,
                vigencia_inicio=vig_ini,
                vigencia_fim=vig_fim,
                texto=texto,
                texto_entrega=texto_ent,
                metadata=meta_dict,
            )
        return [dict(c, **por_id[c["chunk_id"]]) for c in candidatos if c["chunk_id"] in por_id]

    def buscar(self, pergunta: str, config: Configuracao | None = None) -> tuple[list[dict], dict]:
        config = config or Configuracao()
        inicio = time.monotonic()
        consulta = expandir(pergunta) if config.expandir_sinonimos else pergunta
        vetor = self.vetor(consulta) if config.usar_semantica else None

        candidatos: list[dict] = []
        for fonte in config.fontes:
            candidatos.extend(self.candidatos_fonte(fonte, consulta, config, vetor))
        candidatos = self.conteudo(candidatos)

        if config.usar_reranker and self.reranker is not None and candidatos:
            self.reranker.max_length = config.reranker_max_length or self._max_length_original
            escores = self.reranker.predict([(consulta, c["texto"]) for c in candidatos], show_progress_bar=False)
            for c, s in zip(candidatos, escores, strict=True):
                c["rerank"] = float(s)
            candidatos.sort(key=lambda c: (-c["rerank"], c["chunk_id"]))
        else:
            candidatos.sort(key=lambda c: (-c["rrf"], c["fonte"], c["chunk_id"]))

        unidades: list[dict] = []
        vistas: dict[tuple[str, str], dict] = {}
        for posicao, c in enumerate(candidatos, 1):
            chave = (c["fonte"], c["unidade"])
            if chave in vistas:
                vistas[chave]["chunks"].append(c)
                continue
            u = dict(
                fonte=c["fonte"],
                unidade=c["unidade"],
                posicao_chunk=posicao,
                chunks=[c],
                escore=c.get("rerank", c["rrf"]),
            )
            vistas[chave] = u
            unidades.append(u)

        por_fonte = {f: [u for u in unidades if u["fonte"] == f] for f in config.fontes}
        if config.entrega_por_fonte:
            entregues = [u for f in config.fontes for u in por_fonte[f][: config.entrega_por_fonte.get(f, 0)]]
        else:
            entregues = unidades[: config.top_k]

        for u in entregues:
            c0 = u["chunks"][0]
            meta = dict(c0.get("metadata") or {})
            u["versao"] = c0.get("versao", "em_uso")
            u["tipo_fonte"] = c0.get("tipo_fonte")
            u["referencia"] = c0.get("referencia")
            u["vigencia_inicio"] = c0.get("vigencia_inicio")
            u["vigencia_fim"] = c0.get("vigencia_fim")
            if u["fonte"] == "precedentes":
                dados_prec = {
                    "id": u["unidade"],
                    "nome_citacao": meta.get("nome_citacao") or c0.get("referencia") or u["unidade"],
                    "titulo": meta.get("titulo") or "",
                    "texto_busca": c0.get("texto_entrega") or c0.get("texto") or "",
                    "situacao": meta.get("situacao", "vigente"),
                    "alerta_vigencia": meta.get("alerta_vigencia"),
                }
                u["texto"] = texto_precedente(dados_prec, com_lei_posterior=config.alerta_lei_posterior)
                meta["alerta_lei_posterior"] = (
                    alerta_lei_posterior(u["unidade"]) if config.alerta_lei_posterior else None
                )
            else:
                u["texto"] = c0.get("texto_entrega") or c0["texto"]
            u["metadata"] = meta

        diagnostico = dict(
            segundos=time.monotonic() - inicio,
            candidatos=len(candidatos),
            unidades=len(unidades),
            pergunta_busca=consulta,
            indice="corpus_juridico",
            ranking_unidades=[(u["fonte"], u["unidade"]) for u in unidades],
            ranking_por_fonte={f: [(u["fonte"], u["unidade"]) for u in lista] for f, lista in por_fonte.items()},
            com_cotas=bool(config.entrega_por_fonte),
            candidatos_detalhe=[
                dict(fonte=c["fonte"], unidade=c["unidade"], metadata=c["metadata"]) for c in candidatos
            ],
        )
        return entregues, diagnostico


def indexar_trechos_usuario(
    conexao: Any,
    conta_id: str,
    tarefa_id: str,
    segmentos: Segmentos,
    encoder: Any,
    *,
    expira_em: Any = None,
) -> int:
    """Indexa os trechos do documento do usuário em `trechos_usuario` (isolado por `conta_id`)."""
    if not isinstance(conta_id, str) or not conta_id.strip():
        raise ValueError("conta_id obrigatório para indexar trechos do usuário (RNF01).")
    if not segmentos.trechos:
        return 0
    textos = [t.texto for t in segmentos.trechos]
    vetores = encoder.encode(textos, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
    inseridos = 0
    for trecho, vec in zip(segmentos.trechos, vetores, strict=True):
        pos = trecho.posicoes[0].model_dump() if trecho.posicoes else {"pagina": 1, "x0": 0, "y0": 0, "x1": 0, "y1": 0}
        conexao.execute(
            "INSERT INTO trechos_usuario (id, conta_id, tarefa_id, parte, texto, posicao, embedding, expira_em) "
            "VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s) "
            "ON CONFLICT (conta_id, id) DO UPDATE SET texto = EXCLUDED.texto, embedding = EXCLUDED.embedding, "
            "expira_em = EXCLUDED.expira_em",
            (
                f"{tarefa_id}:{trecho.id}",
                conta_id,
                tarefa_id,
                trecho.parte,
                trecho.texto,
                _json_dumps(pos),
                np.asarray(vec, dtype=np.float32),
                expira_em,
            ),
        )
        inseridos += 1
    return inseridos


def buscar_trechos_usuario(
    conexao: Any,
    conta_id: str,
    pergunta: str,
    vetor: np.ndarray | None,
    k: int = 5,
) -> list[dict[str, Any]]:
    """Função única de leitura em `trechos_usuario`: exige `conta_id` não vazio (isolamento LGPD)."""
    if not isinstance(conta_id, str) or not conta_id.strip():
        raise ValueError("conta_id obrigatório para consultar trechos_usuario (isolamento LGPD).")

    sem_ids: list[str] = []
    if vetor is not None:
        sem_rows = conexao.execute(
            "SELECT id FROM trechos_usuario "
            "WHERE conta_id = %s AND (expira_em IS NULL OR expira_em > now()) "
            "ORDER BY embedding <=> %s, id LIMIT %s",
            (conta_id, vetor, max(k * 2, k)),
        ).fetchall()
        sem_ids = [r[0] for r in sem_rows]

    lex_rows = conexao.execute(
        "SELECT id FROM trechos_usuario, plainto_tsquery('portuguese', %s) AS q "
        "WHERE conta_id = %s AND (expira_em IS NULL OR expira_em > now()) AND tsv @@ q "
        "ORDER BY ts_rank_cd(tsv, q, 32) DESC, id LIMIT %s",
        (pergunta, conta_id, max(k * 2, k)),
    ).fetchall()
    lex_ids = [r[0] for r in lex_rows]

    ordem, escores = rrf([lst for lst in (sem_ids, lex_ids) if lst])
    alvos = ordem[:k]
    if not alvos:
        return []

    rows = conexao.execute(
        "SELECT id, tarefa_id, parte, texto, posicao FROM trechos_usuario "
        "WHERE conta_id = %s AND id = ANY(%s)",
        (conta_id, alvos),
    ).fetchall()
    por_id = {
        r[0]: dict(id=r[0], tarefa_id=r[1], parte=r[2], texto=r[3], posicao=r[4], rrf=escores.get(r[0], 0.0))
        for r in rows
    }
    return [por_id[tid] for tid in alvos if tid in por_id]


def para_contrato_evidencias(
    tarefa_id: str,
    consulta: str,
    entregues: list[dict],
    *,
    limiar_reranker: float = -10.0,
) -> Evidencias:
    """Converte as unidades entregues pelo recuperador no contrato tipado `contratos.Evidencias`."""
    trechos: list[TrechoEvidencia] = []
    for u in entregues:
        meta = u.get("metadata") or {}
        tipo_bruto = u.get("tipo_fonte") or (
            "lei" if u.get("fonte") == "legislacao" else ("sumula" if u.get("fonte") == "precedentes" else "ementa")
        )
        tipo_contrato = MAPA_TIPO_CONTRATO.get(tipo_bruto, "ementa")
        referencia = (
            meta.get("nome_citacao")
            or u.get("referencia")
            or meta.get("artigo_ref")
            or meta.get("processo_cnj")
            or str(u.get("unidade", ""))
        )
        vig_ini = u.get("vigencia_inicio")
        vig_fim = u.get("vigencia_fim")
        trechos.append(
            TrechoEvidencia(
                id=str(u["unidade"]),
                indice="corpus_juridico",
                tipo_fonte=tipo_contrato,  # type: ignore[arg-type]
                texto=str(u.get("texto", "")),
                fonte=str(referencia),
                versao=str(u.get("versao", "em_uso")),
                vigencia_inicio=vig_ini if isinstance(vig_ini, date) else None,
                vigencia_fim=vig_fim if isinstance(vig_fim, date) else None,
                nota_reranker=float(u.get("escore", 0.0)),
            )
        )
    sem_fonte_segura = not any(t.nota_reranker >= limiar_reranker for t in trechos) if trechos else True
    return Evidencias(tarefa_id=tarefa_id, consulta=consulta, trechos=trechos, sem_fonte_segura=sem_fonte_segura)


def _json_dumps(valor: Any) -> str:
    import json

    return json.dumps(valor, ensure_ascii=False)
