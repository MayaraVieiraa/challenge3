"""Gera o conjunto sintético da semana 5 a partir dos documentos fictícios de `documentos/`.

Para cada documento: PDF nativo (como o do PJe), PDF escaneado (só imagem) e fotos simuladas, uma por página,
em condições variadas (inclinação, desfoque, pouca luz, reflexo, baixa resolução, corte, duas páginas na mesma
foto). Cada variação tem o resultado esperado da checagem de qualidade (aceitar ou recusar), definido antes de
rodar o leitor. Não substitui as fotos reais do grupo (issue #29): serve para calibrar e para o CI.

    python -m avaliacao.multimodal.gerar_conjunto            # grava em dados/output/multimodal/
"""
from __future__ import annotations

import argparse
import html
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
DOCUMENTOS = Path(__file__).resolve().parent / "documentos"
SAIDA = RAIZ / "dados" / "output" / "multimodal"
RODAPE = "Documento fictício criado para testes do Lexai · Assinado eletronicamente · Página {n} de {total}"


@dataclass(frozen=True)
class Variacao:
    nome: str
    esperado: str  # aceitar | recusar
    descricao: str
    angulo: float = 1.5
    perspectiva: float = 0.02
    sombra: float = 0.15
    ruido: float = 3.0
    jpeg: int = 85
    desfoque: float = 0.0
    brilho: float = 1.0
    lavada: float = 0.0       # 0..1: mistura com branco (reflexo, foto estourada)
    largura: int | None = None  # reduz a foto para esta largura (px)
    corte_direita: float = 0.0
    dpi: int = 200
    fundo: bool = True
    duas_paginas: bool = False


VARIACOES = [
    Variacao("print_tela", "aceitar", "print da tela do PJe, sem fundo, 110 dpi", angulo=0, perspectiva=0, sombra=0,
             ruido=0, jpeg=95, dpi=110, fundo=False),
    Variacao("foto_boa", "aceitar", "foto de cima, boa luz, leve inclinação"),
    Variacao("inclinada_7", "aceitar", "folha girada 7°", angulo=7),
    Variacao("inclinada_15", "aceitar", "folha girada 15°", angulo=-15),
    Variacao("inclinada_35", "recusar", "folha girada 35°", angulo=35),
    Variacao("desfoque_leve", "aceitar", "leve tremida", desfoque=1.0),
    Variacao("desfocada", "recusar", "fora de foco", desfoque=4.0),
    Variacao("sombra_forte", "aceitar", "sombra da mão sobre metade da página", sombra=0.55),
    Variacao("escura", "recusar", "ambiente escuro, sem flash", brilho=0.32, ruido=8),
    Variacao("lavada", "recusar", "reflexo forte, texto apagado", lavada=0.8),
    Variacao("baixa_resolucao", "recusar", "foto de longe / imagem reduzida (600 px)", largura=600),
    Variacao("cortada", "recusar", "lado direito da página fora da foto", corte_direita=0.3),
    Variacao("duas_paginas", "aceitar", "duas páginas lado a lado na mesma foto", duas_paginas=True),
]


def texto_para_html(texto: str) -> str:
    partes = []
    for par in texto.strip().split("\n\n"):
        linhas = [html.escape(li) for li in par.splitlines()]
        corpo = "<br/>".join(linhas)
        titulo = par.isupper() and len(par) < 400
        partes.append(f'<p style="text-align:{"center" if titulo else "justify"};'
                      f'font-weight:{"bold" if titulo else "normal"}">{corpo}</p>')
    return "".join(partes)


def gerar_pdf_nativo(texto: str, destino: Path) -> None:
    import pymupdf

    css = "* {font-family: sans-serif; font-size: 10.5pt; line-height: 1.35} p {margin: 0 0 7pt 0}"
    story = pymupdf.Story(html=texto_para_html(texto), user_css=css)
    escritor = pymupdf.DocumentWriter(str(destino))
    a4 = pymupdf.paper_rect("a4")
    area = a4 + (62, 60, -62, -70)
    mais = True
    while mais:
        dispositivo = escritor.begin_page(a4)
        mais, _ = story.place(area)
        story.draw(dispositivo)
        escritor.end_page()
    escritor.close()
    with pymupdf.open(destino) as doc:  # rodapé repetido (o leitor deve removê-lo)
        for n, pagina in enumerate(doc, start=1):
            pagina.insert_text((62, a4.height - 36), RODAPE.format(n=n, total=len(doc)), fontsize=7.5, color=(0.3, 0.3, 0.3))
        doc.saveIncr()


def renderizar(pdf: Path, dpi: int) -> list[np.ndarray]:
    import pymupdf

    paginas = []
    with pymupdf.open(pdf) as doc:
        for p in doc:
            pix = p.get_pixmap(dpi=dpi)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
            paginas.append(np.ascontiguousarray(img[:, :, ::-1]))
    return paginas


def gerar_pdf_escaneado(paginas: list[np.ndarray], destino: Path, rng: np.random.Generator) -> None:
    import cv2
    import pymupdf

    doc = pymupdf.open()
    for img in paginas:
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        cinza = np.clip(cinza * 0.97 + rng.normal(0, 4, cinza.shape), 0, 255).astype(np.uint8)
        ok, png = cv2.imencode(".png", q_rotacionar(cinza, 0.6))
        pagina = doc.new_page(width=595, height=842)
        pagina.insert_image(pagina.rect, stream=png.tobytes())
    doc.save(destino)


def q_rotacionar(img: np.ndarray, angulo: float, fundo=255) -> np.ndarray:
    import cv2

    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angulo, 1.0)
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_CUBIC, borderValue=fundo)


def simular_foto(pagina: np.ndarray, v: Variacao, rng: np.random.Generator) -> np.ndarray:
    import cv2

    img = pagina.astype(np.float32)
    h, w = img.shape[:2]
    if v.fundo:  # página sobre uma mesa, com margem, perspectiva e rotação
        margem = int(0.08 * w)
        mesa = np.full((h + 2 * margem, w + 2 * margem, 3), (62, 84, 104), np.float32)
        mesa += rng.normal(0, 6, mesa.shape)
        H, W = mesa.shape[:2]
        p = v.perspectiva
        origem = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        destino = np.float32([[margem + p * w, margem], [margem + w - p * w * 0.5, margem + p * h * 0.3],
                              [margem + w, margem + h], [margem, margem + h - p * h * 0.2]])
        m = cv2.getPerspectiveTransform(origem, destino)
        folha = cv2.warpPerspective(img, m, (W, H), flags=cv2.INTER_LINEAR, borderValue=(-1, -1, -1))
        mascara = folha[:, :, 0] >= 0
        mesa[mascara] = folha[mascara]
        img = mesa
        if v.angulo:
            centro = (W / 2, H / 2)
            r = cv2.getRotationMatrix2D(centro, v.angulo, 1.0)
            cos, sen = abs(r[0, 0]), abs(r[0, 1])
            nw, nh = int(H * sen + W * cos), int(H * cos + W * sen)
            r[0, 2] += nw / 2 - W / 2
            r[1, 2] += nh / 2 - H / 2
            img = cv2.warpAffine(img, r, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=(62, 84, 104))
    h, w = img.shape[:2]
    if v.sombra:  # gradiente de luz: um lado mais escuro
        grad = np.linspace(1.0 - v.sombra, 1.0, w, dtype=np.float32)[None, :, None]
        img = img * grad
    if v.brilho != 1.0:
        img = img * v.brilho
    if v.lavada:
        img = img * (1 - v.lavada) + 255 * v.lavada
    if v.desfoque:
        img = cv2.GaussianBlur(img, (0, 0), v.desfoque)
    if v.ruido:
        img = img + rng.normal(0, v.ruido, img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    if v.corte_direita:
        img = img[:, : int(w * (1 - v.corte_direita))]
    if v.largura:
        f = v.largura / img.shape[1]
        img = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, v.jpeg])
    return cv2.imdecode(jpg, cv2.IMREAD_COLOR)


def gerar(saida: Path = SAIDA, semente: int = 20261124) -> dict:
    import cv2

    rng = np.random.default_rng(semente)
    saida.mkdir(parents=True, exist_ok=True)
    manifesto = dict(semente=semente, variacoes=[asdict(v) for v in VARIACOES], documentos=[])
    for arq in sorted(DOCUMENTOS.glob("*.txt")):
        nome = arq.stem
        pasta = saida / nome
        pasta.mkdir(exist_ok=True)
        pdf = pasta / "nativo.pdf"
        gerar_pdf_nativo(arq.read_text(encoding="utf-8"), pdf)
        paginas_200 = renderizar(pdf, 200)
        gerar_pdf_escaneado(paginas_200, pasta / "escaneado.pdf", rng)
        item = dict(documento=nome, paginas=len(paginas_200), arquivos={"pdf_nativo": [str(pdf.relative_to(saida))],
                                                                        "pdf_escaneado": [f"{nome}/escaneado.pdf"]})
        for v in VARIACOES:
            base = renderizar(pdf, v.dpi) if v.dpi != 200 else paginas_200
            if v.duas_paginas:
                if len(base) < 2:
                    continue
                pares = [base[i:i + 2] for i in range(0, len(base), 2)]
                fotos = []
                for par in pares:
                    if len(par) == 2:
                        h = max(p.shape[0] for p in par)
                        junta = np.hstack([np.pad(p, ((0, h - p.shape[0]), (0, 30), (0, 0)), constant_values=255) for p in par])
                    else:
                        junta = par[0]
                    fotos.append(simular_foto(junta, v, rng))
            else:
                fotos = [simular_foto(p, v, rng) for p in base]
            caminhos = []
            for i, f in enumerate(fotos, start=1):
                c = pasta / f"foto_{v.nome}_p{i}.jpg"
                cv2.imwrite(str(c), f, [cv2.IMWRITE_JPEG_QUALITY, 95])
                caminhos.append(str(c.relative_to(saida)))
            item["arquivos"][v.nome] = caminhos
        manifesto["documentos"].append(item)
    (saida / "manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifesto


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--saida", type=Path, default=SAIDA)
    a = ap.parse_args()
    m = gerar(a.saida)
    print(f"{len(m['documentos'])} documentos × ({len(VARIACOES)} variações de foto + 2 PDFs) em {a.saida}")


if __name__ == "__main__":
    main()
