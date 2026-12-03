"""Monta o sistema multiagente com os componentes reais (usado pela CLI de demo e pelo worker)."""
from __future__ import annotations

import os
from pathlib import Path

from .analise import AgenteAnalise
from .comunicacao import AgenteComunicacao
from .llm import ClienteOllama
from .orquestrador import Orquestrador
from .pesquisa import AgentePesquisa
from .triagem import AgenteTriagem
from .validacao import AgenteValidacao

# Recorte de jurisprudência anonimizado (Eng. de dados): entra por padrão no buscador local quando existe.
JURISPRUDENCIA_PADRAO = Path(__file__).resolve().parents[3] / "corpus" / "jurisprudencia" / "recorte_demo.jsonl"


def _device_padrao() -> str | None:
    """GPU do M4 quando disponível: com o NLI na CPU a Validação fica ~7× mais lenta (bateria de 19/11)."""
    try:
        import torch

        return "mps" if torch.backends.mps.is_available() else None
    except ImportError:
        return None


def montar(buscador: str = "local", modelo: str | None = None, nli: bool = True, reranker: bool = True,
           jurisprudencia: str | None = None, device: str | None = None, **kw) -> Orquestrador:
    """Reranker, verificador e limiares vêm das versões em uso (worker/modelos/registro.py: MLflow ou fixado)."""
    from worker.modelos.registro import em_uso

    modelos = em_uso()
    rr, nli_cfg = modelos["reranker"], modelos["verificador_nli"]
    device = device or os.getenv("DISPOSITIVO") or None
    llm = ClienteOllama(modelo)
    buscador = os.getenv("LEXAI_BUSCADOR", buscador)
    if buscador == "corpus":  # índice único corpus_juridico, versão em uso (decisão 0001)
        from worker.ingestao.corpus_juridico import buscador_em_uso
        busca = buscador_em_uso(usar_reranker=reranker, device=device, reranker_modelo=rr.repo,
                                reranker_revisao=rr.revisao)
    elif buscador == "pgvector":
        from .buscadores import BuscadorPgvector
        busca = BuscadorPgvector(os.environ["DATABASE_URL_LEGADO"], device=device or "cpu")
    else:
        from .buscadores import BuscadorLocal
        if jurisprudencia is None and JURISPRUDENCIA_PADRAO.exists():
            jurisprudencia = str(JURISPRUDENCIA_PADRAO)
        busca = BuscadorLocal(jurisprudencia=jurisprudencia or None, usar_reranker=reranker, device=device,
                              reranker_modelo=rr.repo, reranker_revisao=rr.revisao)
    verificador = None
    if nli:
        from worker.evidencia.verificador import VerificadorNLI
        verificador = VerificadorNLI(nli_cfg.repo, device=device or _device_padrao(), revisao=nli_cfg.revisao)
    extra = dict(buscador=busca.versao, **({"reranker": rr.rotulo} if reranker else {}))
    validacao = AgenteValidacao(verificador, limiar_sustenta=nli_cfg.limiar("sustenta", 0.55),
                                limiar_lexical=nli_cfg.limiar("sobreposicao_lexical", 0.2), versoes_extra=extra)
    return Orquestrador(
        AgenteTriagem(), AgentePesquisa(busca, llm=llm, limiar=rr.limiar("nota_minima")), AgenteAnalise(llm),
        AgenteComunicacao(llm), validacao, **kw)
