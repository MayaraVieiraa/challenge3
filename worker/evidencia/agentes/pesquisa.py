from __future__ import annotations

import re
import unicodedata

from pydantic import BaseModel, Field

from contratos import Evidencias, TrechoEvidencia
from contratos.agentes import EstadoTarefa
from worker.evidencia.categorias import aplicavel

from .base import Agente, Saida
from .buscadores import Buscador
from .expansao import expandir
from .llm import LLM

_PALAVRA = re.compile(r"[a-z0-9]{4,}")
_VAZIAS = {"para", "pela", "pelo", "como", "qual", "quais", "esse", "essa", "este", "esta", "isso", "meu", "minha",
           "documento", "decisao", "sentenca", "acordao", "processo", "sobre", "significa", "quer", "dizer", "aqui",
           "foram", "sido", "seus", "suas", "mais", "porque", "quando", "onde", "entao", "tambem"}


def _termos(texto: str) -> set[str]:
    t = "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))
    return {p for p in _PALAVRA.findall(t) if p not in _VAZIAS}


def trechos_do_documento(consulta: str, trechos: list[TrechoEvidencia], maximo: int = 3) -> list[TrechoEvidencia]:
    """Rank the user's masked document snippets by overlap with the original question."""
    alvo = _termos(consulta)
    if not alvo:
        return []
    notas = [(len(alvo & _termos(t.texto)) / len(alvo), i, t) for i, t in enumerate(trechos)]
    melhores = sorted((n for n in notas if n[0] > 0), key=lambda n: (-n[0], n[1]))[:maximo]
    return [t.model_copy(update={"nota_reranker": round(n, 3)}) for n, _, t in melhores]


# Pergunta sobre o que está no documento da pessoa (e não sobre o que diz a lei).
_SOBRE_O_CASO = re.compile(
    r"\b(reclamantes?|reclamad[ao]s?|documento|acordao|(?:essa|esta|nessa|nesta|minha|na|a) (?:sentenca|decisao)|"
    r"o que aconteceu|foi decidido|(?:o|meu) recurso d[oae])\b")
_PEDE_A_LEI = re.compile(r"\b(lei|leis|legislacao|clt|constituicao|sumula)\b")
MAXIMO_DO_DOCUMENTO = 6


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def sobre_o_caso(pergunta: str) -> bool:
    t = _sem_acento(pergunta)
    return _SOBRE_O_CASO.search(t) is not None and _PEDE_A_LEI.search(t) is None


def trechos_do_caso(pergunta: str, trechos: list[TrechoEvidencia]) -> list[TrechoEvidencia]:
    """Para perguntas sobre o documento: os trechos parecidos com a pergunta, o dispositivo (o que foi decidido, mesmo
    sem palavra em comum) e o começo do documento (cabeçalho e ementa), nessa ordem e sem repetir."""
    dispositivo = [t for t in trechos if "(dispositivo" in t.fonte]
    ordenados = trechos_do_documento(pergunta, trechos, MAXIMO_DO_DOCUMENTO - 2) + dispositivo[:2] + trechos[:2]
    unicos = {}
    for t in ordenados:
        unicos.setdefault(t.id, t)
    return list(unicos.values())[:MAXIMO_DO_DOCUMENTO]


def _grupo(trecho: TrechoEvidencia) -> str:
    return "lei" if trecho.tipo_fonte == "lei" else "jurisprudencia"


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

    def _buscar_no_corpus(self, consulta: str, contexto: str) -> list[TrechoEvidencia]:
        """Busca no corpus sem as regras de categoria que o contexto não pede, repondo as vagas que elas ocupavam."""
        achados = self.buscador.buscar(consulta, por_fonte=self.por_fonte)
        if self.limiar is not None:
            achados = [t for t in achados if t.nota_reranker >= self.limiar]
        bons = [t for t in achados if aplicavel(t, contexto)]
        if len(bons) == len(achados):
            return bons
        mais = self.buscador.buscar(consulta, por_fonte=self.por_fonte + len(achados) - len(bons) + 2)
        vistos = {t.id for t in bons}
        for t in mais:
            if (t.id not in vistos and aplicavel(t, contexto) and (self.limiar is None or t.nota_reranker >= self.limiar)
                    and sum(_grupo(b) == _grupo(t) for b in bons) < self.por_fonte):
                bons.append(t)
                vistos.add(t.id)
        return bons

    def executar(self, estado: EstadoTarefa) -> Saida:
        reformulou = estado.evidencias is not None  # segunda passada = pedido da Validação
        acrescentados: list[str] = []
        if reformulou:
            estado.consulta = self._reformular(estado)
        elif self.expandir:
            # 1ª busca: acrescenta o vocabulário da lei ao da pessoa (ex.: "demissão" → "extinção do contrato").
            estado.consulta, acrescentados = expandir(estado.consulta)
        pergunta = (estado.triagem.pergunta_sanitizada if estado.triagem else estado.consulta) or ""
        documento = estado.documento.trechos if estado.documento is not None else []
        do_documento: list[TrechoEvidencia] = []
        if documento and sobre_o_caso(pergunta):
            # O que aconteceu no caso da pessoa só se responde com o documento dela: nada de outros processos.
            trechos = do_documento = trechos_do_caso(pergunta, documento)
        else:
            contexto = "\n".join([pergunta, *(t.texto for t in documento)])
            trechos = self._buscar_no_corpus(estado.consulta, contexto)
            if documento:
                # Com o documento na conversa, a ementa de outro processo se confunde com o caso da pessoa.
                trechos = [t for t in trechos if t.tipo_fonte != "ementa"]
                do_documento = trechos_do_documento(pergunta, documento, self.por_fonte)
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
