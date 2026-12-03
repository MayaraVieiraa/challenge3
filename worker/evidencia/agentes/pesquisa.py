from __future__ import annotations

import re
import unicodedata

from pydantic import BaseModel, Field

from contratos import Evidencias, TrechoEvidencia
from contratos.agentes import EstadoTarefa

from .base import Agente, Saida
from .buscadores import Buscador
from .expansao import expandir
from .llm import LLM

_PALAVRA = re.compile(r"[a-z0-9]{4,}")
# palavras comuns que não dizem nada sobre o trecho (as de 3 letras ou menos já ficam de fora)
_VAZIAS = {"para", "pela", "pelo", "como", "qual", "quais", "esse", "essa", "este", "esta", "isso", "meu", "minha",
           "documento", "decisao", "sentenca", "acordao", "processo", "sobre", "significa", "quer", "dizer", "aqui",
           "foram", "sido", "seus", "suas", "mais", "porque", "quando", "onde", "entao", "tambem"}


def _termos(texto: str) -> set[str]:
    t = "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))
    return {p for p in _PALAVRA.findall(t) if p not in _VAZIAS}


def trechos_do_documento(consulta: str, trechos: list[TrechoEvidencia], maximo: int = 3) -> list[TrechoEvidencia]:
    """Trechos do documento da pessoa que dividem termos com a pergunta, os mais parecidos primeiro.

    Sobreposição de termos, sem embedding: o documento é curto e já está segmentado, e assim a pergunta sobre ele não
    depende do pgvector nem de mais um modelo na memória. A nota (0–1) é a fração dos termos da pergunta presentes no
    trecho; quem decide se a frase se sustenta continua sendo o verificador NLI."""
    alvo = _termos(consulta)
    if not alvo:
        return []
    notas = [(len(alvo & _termos(t.texto)) / len(alvo), i, t) for i, t in enumerate(trechos)]
    melhores = sorted((n for n in notas if n[0] > 0), key=lambda n: (-n[0], n[1]))[:maximo]
    return [t.model_copy(update={"nota_reranker": round(n, 3)}) for n, _, t in melhores]


class ConsultaReformulada(BaseModel):
    consulta: str = Field(description="consulta curta em termos jurídicos trabalhistas, sem dados pessoais")


class AgentePesquisa(Agente):
    nome = "pesquisa"
    responsabilidade = ("Research Agent: expande a consulta com o vocabulário da lei, faz busca híbrida (palavra-chave + vetor, "
                        "RRF) e reranker no corpus jurídico, "
                        "com cota por tipo de fonte; descarta trechos abaixo do limiar e sinaliza falta de fonte segura; "
                        "reformula a consulta quando a Validação pede nova busca.")

    def __init__(self, buscador: Buscador, llm: LLM | None = None, limiar: float | None = None, por_fonte: int = 3,
                 expandir: bool = True):
        self.buscador, self.llm, self.limiar, self.por_fonte = buscador, llm, limiar, por_fonte
        self.expandir = expandir

    def _reformular(self, estado: EstadoTarefa) -> str:
        if self.llm is None:
            return f"{estado.consulta} CLT direito do trabalho"
        r = self.llm.gerar(
            "Você reescreve perguntas de trabalhadores como consultas de busca em legislação trabalhista brasileira. "
            "Use os termos técnicos (ex.: verbas rescisórias, aviso prévio, art. 477 da CLT). Responda só a consulta.",
            f"Pergunta: {estado.triagem.pergunta_sanitizada}\nConsulta anterior, que não achou fonte suficiente: "
            f"{estado.consulta}", ConsultaReformulada)
        return r.consulta

    def executar(self, estado: EstadoTarefa) -> Saida:
        reformulou = estado.evidencias is not None  # segunda passada = pedido da Validação
        acrescentados: list[str] = []
        if reformulou:
            estado.consulta = self._reformular(estado)
        elif self.expandir:
            # 1ª busca: acrescenta o vocabulário da lei ao da pessoa (ex.: "demissão" → "extinção do contrato").
            estado.consulta, acrescentados = expandir(estado.consulta)
        trechos = self.buscador.buscar(estado.consulta, por_fonte=self.por_fonte)
        if self.limiar is not None:
            trechos = [t for t in trechos if t.nota_reranker >= self.limiar]
        do_documento: list[TrechoEvidencia] = []
        if estado.documento is not None and estado.documento.trechos:
            # a pergunta original (sanitizada), não a consulta expandida com o vocabulário da lei
            pergunta = estado.triagem.pergunta_sanitizada if estado.triagem else estado.consulta
            do_documento = trechos_do_documento(pergunta or "", estado.documento.trechos, self.por_fonte)
            trechos = do_documento + trechos
        estado.evidencias = Evidencias(tarefa_id=estado.tarefa_id, consulta=estado.consulta, trechos=trechos,
                                       sem_fonte_segura=not trechos)
        tipos = {}
        for t in trechos:
            tipos[t.tipo_fonte] = tipos.get(t.tipo_fonte, 0) + 1
        resumo = (f"{'consulta reformulada: ' + repr(estado.consulta) + '; ' if reformulou else ''}"
                  f"{len(trechos)} trechos ({', '.join(f'{v} {k}' for k, v in tipos.items()) or 'nenhum'})"
                  f"{' — SEM FONTE SEGURA' if not trechos else ''}")
        if acrescentados:
            resumo = f"consulta expandida (+{len(acrescentados)} termos da lei); " + resumo
        return Saida(resumo, dict(consulta=estado.consulta, termos_acrescentados=acrescentados,
                                  buscador=self.buscador.versao,
                                  do_documento=len(do_documento),
                                  trechos=[dict(id=t.id, fonte=t.fonte, nota=t.nota_reranker) for t in trechos]),
                     tipo="aviso" if not trechos else "resultado")
