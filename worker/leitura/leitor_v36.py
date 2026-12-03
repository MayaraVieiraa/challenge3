"""Leitor (Eng. de dados): PDF nativo (PyMuPDF) + limpeza + fallback para OCR em foto/PDF digitalizado.

Integração v3.6 (Davi): fica ao lado do módulo da main de mesmo nome sem `_v36`, que é o usado pelo worker.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from contratos import Bloco, DocumentoLido, Pagina
from contratos.base import Posicao

EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def corrigir_hifenizacao(texto: str) -> str:
    """Une palavras quebradas por hífen no fim da linha (preservando hífens reais quando possível)."""
    texto = re.sub(r"([A-Za-zÀ-ÿ])-\s*\n\s*([a-záéíóúâêôãõç])", r"\1\2", texto)
    return re.sub(r"[ \t]*\n[ \t]*", " ", texto).strip()


def remover_cabecalho_rodape(
    paginas_blocos: list[list[tuple[str, tuple[float, float, float, float]]]],
) -> list[list[tuple[str, tuple[float, float, float, float]]]]:
    """Remove textos repetidos idênticos em >= 60% das páginas (quando há >= 3 páginas)."""
    if len(paginas_blocos) < 3:
        return paginas_blocos
    contagem: Counter[str] = Counter()
    for blocos in paginas_blocos:
        unicos = {re.sub(r"\d+", "#", txt.strip()) for txt, _ in blocos if txt.strip()}
        contagem.update(unicos)

    limiar = max(2, int(len(paginas_blocos) * 0.6))
    repetidos = {padrao for padrao, qtd in contagem.items() if qtd >= limiar and len(padrao) <= 160}
    if not repetidos:
        return paginas_blocos

    return [
        [(txt, pos) for txt, pos in blocos if re.sub(r"\d+", "#", txt.strip()) not in repetidos]
        for blocos in paginas_blocos
    ]


def ler_pdf(tarefa_id: str, caminho: str) -> DocumentoLido:
    import pymupdf  # import tardio: só o worker tem a dependência

    paginas_brutas: list[list[tuple[str, tuple[float, float, float, float]]]] = []
    with pymupdf.open(caminho) as doc:
        for pagina in doc:
            blocos_pag = [
                (corrigir_hifenizacao(b[4]), (float(b[0]), float(b[1]), float(b[2]), float(b[3])))
                for b in pagina.get_text("blocks")
                if b[4].strip()
            ]
            paginas_brutas.append(blocos_pag)

    paginas_limpas = remover_cabecalho_rodape(paginas_brutas)
    paginas: list[Pagina] = []
    for n, blocos_pag in enumerate(paginas_limpas, start=1):
        blocos = [
            Bloco(
                id=f"p{n}b{i}",
                texto=txt,
                posicao=Posicao(pagina=n, x0=pos[0], y0=pos[1], x1=pos[2], y1=pos[3]),
            )
            for i, (txt, pos) in enumerate(blocos_pag)
            if txt
        ]
        paginas.append(Pagina(numero=n, blocos=blocos))

    tem_texto = any(p.blocos for p in paginas)
    return DocumentoLido(
        tarefa_id=tarefa_id,
        origem="nativo",
        qualidade_leitura=1.0 if tem_texto else 0.0,
        motivo_baixa_qualidade=None if tem_texto else "PDF sem texto nativo",
        paginas=paginas,
    )


def ler_documento(tarefa_id: str, caminho: str) -> DocumentoLido:
    """Lê imagem (OCR) ou PDF (texto nativo; se não houver texto nativo, encaminha para OCR)."""
    sufixo = Path(caminho).suffix.lower()
    if sufixo in EXTENSOES_IMAGEM:
        from worker.leitura.ocr_v36 import ler_imagem_ocr

        return ler_imagem_ocr(tarefa_id, caminho)

    doc = ler_pdf(tarefa_id, caminho)
    if doc.qualidade_leitura == 0.0:
        from worker.leitura.ocr_v36 import ler_imagem_ocr

        try:
            import pymupdf

            with pymupdf.open(caminho) as pdf:
                total_pags = min(len(pdf), 5)
                if total_pags > 0:
                    paginas_ocr: list[Pagina] = []
                    notas: list[float] = []
                    primeiro_erro: DocumentoLido | None = None
                    for idx in range(1, total_pags + 1):
                        tmp_img = Path(caminho).with_suffix(f".pagina{idx}.png")
                        pdf[idx - 1].get_pixmap(dpi=200).save(str(tmp_img))
                        try:
                            pag_doc = ler_imagem_ocr(tarefa_id, str(tmp_img), numero_pagina=idx)
                        finally:
                            if tmp_img.exists():
                                tmp_img.unlink()
                        if pag_doc.paginas:
                            paginas_ocr.extend(pag_doc.paginas)
                            notas.append(pag_doc.qualidade_leitura)
                        elif primeiro_erro is None:
                            primeiro_erro = pag_doc
                    if paginas_ocr:
                        media = round(sum(notas) / len(notas), 3)
                        motivo = (
                            "Leitura por OCR com confiança baixa; confira o texto literal."
                            if media < 0.5
                            else None
                        )
                        return DocumentoLido(
                            tarefa_id=tarefa_id,
                            origem="ocr",
                            qualidade_leitura=media,
                            motivo_baixa_qualidade=motivo,
                            paginas=paginas_ocr,
                        )
                    if primeiro_erro is not None:
                        return primeiro_erro
        except Exception:
            pass
    return doc
