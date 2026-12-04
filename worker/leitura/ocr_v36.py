"""OCR e checagem de qualidade de foto (Semana 5 — Eng. de dados).

Avalia nitidez/resolução antes de executar PaddleOCR, evitando alucinar texto em fotos ilegíveis ou cortadas.

Integração v3.6 (Davi): fica ao lado do módulo da main de mesmo nome sem `_v36`, que é o usado pelo worker.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from contratos import Bloco, DocumentoLido, Pagina
from contratos.base import Posicao


@dataclass(frozen=True)
class QualidadeImagem:
    ok: bool
    pontuacao: float
    motivo: str | None = None


def avaliar_qualidade_imagem(caminho: str) -> QualidadeImagem:
    """Verifica existência, dimensões mínimas e nitidez básica da imagem antes do OCR."""
    arq = Path(caminho)
    if not arq.is_file() or arq.stat().st_size < 512:
        return QualidadeImagem(ok=False, pontuacao=0.0, motivo="Imagem vazia, corrompida ou muito pequena.")

    try:
        from PIL import Image, ImageStat
    except ImportError:
        # Sem Pillow instalado: valida apenas tamanho mínimo de arquivo e delega ao OCR.
        return QualidadeImagem(ok=True, pontuacao=0.75, motivo=None)

    try:
        with Image.open(arq) as img:
            largura, altura = img.size
            if largura < 300 or altura < 300:
                return QualidadeImagem(
                    ok=False,
                    pontuacao=0.2,
                    motivo="Resolução muito baixa; tire uma foto mais próxima e bem iluminada.",
                )
            cinza = img.convert("L")
            desvio = ImageStat.Stat(cinza).stddev[0]
            if desvio < 12.0:
                return QualidadeImagem(
                    ok=False,
                    pontuacao=0.25,
                    motivo="Imagem muito escura, lavada ou sem contraste suficiente para leitura.",
                )
            nota = min(1.0, 0.5 + (desvio / 100.0))
            return QualidadeImagem(ok=True, pontuacao=round(nota, 3), motivo=None)
    except Exception:
        return QualidadeImagem(ok=False, pontuacao=0.0, motivo="Não foi possível abrir o arquivo de imagem.")


def _binario_vision() -> Path | None:
    """Compila `ocr_macos.swift` uma vez (swiftc -O) e reaproveita o binário.

    `swift script.swift` recompila a cada chamada: cerca de 50 s por foto no M4, contra menos de 1 s do binário.
    O binário fica em `$LEXAI_CACHE_DIR` (padrão `~/.cache/lexai`) e é refeito quando o .swift muda.
    """
    script = Path(__file__).with_name("ocr_macos.swift")
    swiftc = shutil.which("swiftc")
    if not swiftc or not script.is_file():
        return None
    pasta = Path(os.getenv("LEXAI_CACHE_DIR", Path.home() / ".cache" / "lexai"))
    binario = pasta / "ocr_macos_vision"
    if binario.is_file() and binario.stat().st_mtime >= script.stat().st_mtime:
        return binario
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        temporario = binario.with_suffix(f".{os.getpid()}")
        proc = subprocess.run([swiftc, "-O", str(script), "-o", str(temporario)], capture_output=True, timeout=300,
                              check=False)
        if proc.returncode != 0:
            return None
        temporario.replace(binario)  # troca atômica: dois workers compilando ao mesmo tempo não se atrapalham
        return binario
    except Exception:  # noqa: BLE001 - sem Vision, o leitor cai no PaddleOCR
        return None


def _executar_ocr_macos_vision(caminho: str) -> list[Any] | None:
    """Executa OCR nativo do macOS via Apple Vision (`ocr_macos.swift`), retornando formato compatível."""
    if sys.platform != "darwin":
        return None
    binario = _binario_vision()
    if binario is None:
        return None
    try:
        proc = subprocess.run(
            [str(binario), caminho],
            capture_output=True,
            text=True,
            timeout=180,  # a primeira leitura depois de o Mac ficar parado carrega os modelos da Vision (~75 s)
            check=False,
        )
    except Exception:
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        itens = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    linhas: list[Any] = []
    for item in itens:
        texto = str(item.get("texto") or "").strip()
        if not texto:
            continue
        conf = float(item.get("conf", 0.7))
        caixa = item.get("caixa") or [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]
        linhas.append((caixa, (texto, conf)))
    return linhas


def ler_imagem_ocr(
    tarefa_id: str,
    caminho: str,
    *,
    ocr_engine: Any = None,
    numero_pagina: int = 1,
) -> DocumentoLido:
    """Executa checagem de qualidade e OCR (PaddleOCR ou Apple Vision no macOS), retornando `DocumentoLido`."""
    qualidade = avaliar_qualidade_imagem(caminho)
    if not qualidade.ok:
        return DocumentoLido(
            tarefa_id=tarefa_id,
            origem="ocr",
            qualidade_leitura=qualidade.pontuacao,
            motivo_baixa_qualidade=qualidade.motivo,
            paginas=[],
        )

    linhas: list[Any]
    if ocr_engine is not None:
        resultado = ocr_engine.ocr(caminho, cls=True)
        linhas = resultado[0] if resultado and isinstance(resultado[0], list) else (resultado or [])
    else:
        try:
            from paddleocr import PaddleOCR

            motor = PaddleOCR(use_angle_cls=True, lang="pt", show_log=False)
            resultado = motor.ocr(caminho, cls=True)
            linhas = resultado[0] if resultado and isinstance(resultado[0], list) else (resultado or [])
        except ImportError:
            vision_linhas = _executar_ocr_macos_vision(caminho)
            if vision_linhas is None:
                return DocumentoLido(
                    tarefa_id=tarefa_id,
                    origem="ocr",
                    qualidade_leitura=0.0,
                    motivo_baixa_qualidade="Motor OCR (PaddleOCR) não instalado neste ambiente.",
                    paginas=[],
                )
            linhas = vision_linhas

    blocos: list[Bloco] = []
    confiancas: list[float] = []

    for idx, item in enumerate(linhas):
        if not item or len(item) < 2:
            continue
        caixa, info = item[0], item[1]
        texto = str(info[0]).strip() if info else ""
        conf = float(info[1]) if info and len(info) > 1 else 0.7
        if not texto:
            continue
        xs = [float(pt[0]) for pt in caixa]
        ys = [float(pt[1]) for pt in caixa]
        blocos.append(
            Bloco(
                id=f"p{numero_pagina}b{idx}",
                texto=texto,
                posicao=Posicao(pagina=numero_pagina, x0=min(xs), y0=min(ys), x1=max(xs), y1=max(ys)),
            )
        )
        confiancas.append(conf)

    if not blocos:
        return DocumentoLido(
            tarefa_id=tarefa_id,
            origem="ocr",
            qualidade_leitura=0.0,
            motivo_baixa_qualidade="Nenhum texto legível foi reconhecido na foto; envie outra imagem mais nítida.",
            paginas=[],
        )

    media_conf = sum(confiancas) / len(confiancas)
    nota_final = round(min(qualidade.pontuacao, media_conf), 3)
    motivo = "Leitura por OCR com confiança baixa; confira o texto literal." if nota_final < 0.5 else None
    return DocumentoLido(
        tarefa_id=tarefa_id,
        origem="ocr",
        qualidade_leitura=nota_final,
        motivo_baixa_qualidade=motivo,
        paginas=[Pagina(numero=numero_pagina, blocos=blocos)],
    )
