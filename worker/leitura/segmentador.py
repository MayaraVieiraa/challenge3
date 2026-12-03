"""Segmentador por regras (baseline do Eng. de dados): relatório, fundamentação e dispositivo."""
import re

from contratos import DocumentoLido, Segmentos, Trecho

# Sentença: RELATÓRIO / FUNDAMENTAÇÃO / DISPOSITIVO. Acórdão: ADMISSIBILIDADE, MÉRITO, VOTO / CONCLUSÃO, ACORDAM.
MARCADORES_FUNDAMENTACAO = re.compile(
    r"^\s*(?:[IVX]+\s*[-–.]\s*)?(FUNDAMENTA[ÇC][ÃA]O|M[ÉE]RITO\b|VOTO\b|ADMISSIBILIDADE\b|CONHECIMENTO\b)", re.I)
MARCADORES_DISPOSITIVO = re.compile(
    r"^\s*(?:[IVX]+\s*[-–.]\s*)?(ANTE O EXPOSTO|DISPOSITIVO|ISTO POSTO|POSTO ISSO|DIANTE DO EXPOSTO|PELO EXPOSTO|"
    r"CONCLUS[ÃA]O\b|ACORDAM\b)", re.I)


def segmentar(doc: DocumentoLido) -> Segmentos:
    parte = "relatorio"
    trechos = []
    for pagina in doc.paginas:
        for bloco in pagina.blocos:
            if MARCADORES_DISPOSITIVO.search(bloco.texto):
                parte = "dispositivo"
            elif parte == "relatorio" and MARCADORES_FUNDAMENTACAO.search(bloco.texto):
                parte = "fundamentacao"
            trechos.append(Trecho(id=bloco.id, parte=parte, texto=bloco.texto, posicoes=[bloco.posicao]))
    return Segmentos(tarefa_id=doc.tarefa_id, metodo="regras", trechos=trechos)
