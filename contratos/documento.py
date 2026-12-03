from typing import Literal

from pydantic import Field

from .base import Contrato, Posicao


class Bloco(Contrato):
    id: str
    texto: str
    posicao: Posicao


class Pagina(Contrato):
    numero: int = Field(ge=1)
    blocos: list[Bloco]
    origem: Literal["nativo", "ocr"] = "nativo"
    confianca_ocr: float | None = Field(default=None, ge=0, le=1, description="média das linhas; None no texto nativo")


class DocumentoLido(Contrato):
    """Produz: Leitor (Eng. de dados). Consome: Segmentador."""

    tarefa_id: str
    modalidade: Literal["pdf", "imagem"] = "pdf"
    origem: Literal["nativo", "ocr", "misto"] = Field(description="misto = PDF com páginas nativas e escaneadas")
    qualidade_leitura: float = Field(ge=0, le=1, description="permite ao app dizer 'não consegui ler bem'")
    motivo_baixa_qualidade: str | None = None
    paginas: list[Pagina]
