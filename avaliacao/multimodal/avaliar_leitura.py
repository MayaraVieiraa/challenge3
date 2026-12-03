"""Avaliação do leitor multimodal no conjunto sintético (portão da semana 5: queda PDF × foto; foto ruim recusada).

Para cada documento e cada modalidade (PDF nativo, PDF escaneado, variações de foto):
- decisão da checagem (aceita/recusa) contra o esperado da variação;
- CER e WER do texto lido contra o texto do PDF nativo (também nas recusadas, com OCR forçado: mostra o erro
  que a recusa evitou);
- extração contra o gabarito: tipo, resultado, pedidos, artigos citados e nomes mascarados.

    python -m avaliacao.multimodal.gerar_conjunto
    python -m avaliacao.multimodal.avaliar_leitura          # relatório em avaliacao/multimodal/resultados/
"""
from __future__ import annotations

import argparse
import json
import re
import time
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path

from rapidfuzz.distance import Levenshtein

from worker.leitura.extracao import artigos_citados, classificar, trechos_para_evidencia
from worker.leitura.leitor_multimodal import ler, ler_imagens
from worker.leitura.segmentador import segmentar

AQUI = Path(__file__).resolve().parent
CONJUNTO = AQUI.parents[1] / "dados" / "output" / "multimodal"
GABARITO = {k: v for k, v in json.loads((AQUI / "documentos" / "gabarito.json").read_text(encoding="utf-8")).items()
            if not k.startswith("_")}
RESULTADOS = AQUI / "resultados"
ESPERADO_PDF = {"pdf_nativo": "aceitar", "pdf_escaneado": "aceitar"}


def _norm(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def cer(ref: str, hip: str) -> float:
    ref, hip = _norm(ref), _norm(hip)
    return Levenshtein.distance(ref, hip) / max(len(ref), 1)


def wer(ref: str, hip: str) -> float:
    r, h = _norm(ref).split(), _norm(hip).split()
    return Levenshtein.distance(r, h) / max(len(r), 1)


def texto_lido(leitura) -> str:
    return "\n".join(b.texto for p in leitura.documento.paginas for b in p.blocos)


def avaliar_extracao(leitura, gab: dict) -> dict:
    seg = segmentar(leitura.documento)
    cls = classificar(seg)
    campos = {c.nome: c.valor for c in cls.campos}
    texto = "\n".join(t.texto for t in seg.trechos)
    artigos = artigos_citados(texto)
    procedentes = [_sem_acento(p.pedido) for p in cls.pedidos if p.resultado == "procedente"]
    improcedentes = [_sem_acento(p.pedido) for p in cls.pedidos if p.resultado == "improcedente"]
    acha = lambda termo, lista: any(termo in x for x in lista)  # noqa: E731
    esperados = [(t, "p") for t in gab["procedentes"]] + [(t, "i") for t in gab["improcedentes"]]
    pedidos_ok = sum(acha(t, procedentes if k == "p" else improcedentes) for t, k in esperados)
    trocados = sum(acha(t, improcedentes if k == "p" else procedentes) for t, k in esperados)
    art_ok = sum(a in artigos for a in gab["artigos"])
    trechos = trechos_para_evidencia(seg, "avaliacao")
    juntos = " ".join(t.texto for t in trechos).upper()
    nomes_vazados = sum(_norm(n) in _norm(juntos) for n in gab["nomes"])
    return dict(
        tipo_ok=cls.tipo_documento == gab["tipo_documento"],
        resultado_ok=(campos.get("resultado_geral") == gab["resultado_geral"]
                      and campos.get("resultado_recurso") == gab["resultado_recurso"]),
        pedidos_esperados=len(esperados), pedidos_ok=pedidos_ok, pedidos_trocados=trocados,
        artigos_esperados=len(gab["artigos"]), artigos_ok=art_ok, artigos_extras=len(set(artigos) - set(gab["artigos"])),
        nomes_vazados=nomes_vazados, trechos=len(trechos),
        partes=sorted({t.parte for t in seg.trechos}),
    )


def avaliar(conjunto: Path = CONJUNTO) -> dict:
    manifesto = json.loads((conjunto / "manifesto.json").read_text(encoding="utf-8"))
    esperado = {v["nome"]: v["esperado"] for v in manifesto["variacoes"]} | ESPERADO_PDF
    linhas = []
    for doc in manifesto["documentos"]:
        nome = doc["documento"]
        gab = GABARITO[nome]
        ref = None
        for modalidade, arquivos in doc["arquivos"].items():
            caminhos = [conjunto / a for a in arquivos]
            t0 = time.perf_counter()
            leitura = ler(nome, caminhos)
            ms = (time.perf_counter() - t0) * 1000
            if modalidade == "pdf_nativo":
                ref = texto_lido(leitura)
            linha = dict(documento=nome, modalidade=modalidade, esperado=esperado[modalidade],
                         decisao="aceitar" if leitura.legivel else "recusar", motivos=leitura.motivos,
                         observacoes=leitura.observacoes, qualidade=leitura.documento.qualidade_leitura,
                         ms=round(ms), paginas=len(caminhos) if modalidade.startswith("pdf") is False else doc["paginas"],
                         mensagem=leitura.mensagem)
            if leitura.legivel:
                hip = texto_lido(leitura)
                linha.update(cer=round(cer(ref, hip), 4), wer=round(wer(ref, hip), 4), **avaliar_extracao(leitura, gab))
            elif modalidade not in ESPERADO_PDF:
                forcada = ler_imagens(nome, caminhos, forcar=True)
                hip = texto_lido(forcada)
                linha.update(cer_forcado=round(cer(ref, hip), 4), wer_forcado=round(wer(ref, hip), 4))
            linhas.append(linha)
            print(f"{nome:<30} {modalidade:<16} {linha['decisao']:<8} (esperado {linha['esperado']:<8}) "
                  f"CER {linha.get('cer', linha.get('cer_forcado', float('nan'))):.3f} {','.join(leitura.motivos)} {ms:.0f} ms")
    return dict(data=date.today().isoformat(), conjunto=str(conjunto.relative_to(AQUI.parents[1])),
                semente=manifesto["semente"], linhas=linhas, resumo=resumir(linhas))


def resumir(linhas: list[dict]) -> dict:
    # Recusa: positivo = "recusar". Precisão = recusas corretas / recusas; recall = recusas corretas / fotos ruins.
    vp = sum(li["decisao"] == li["esperado"] == "recusar" for li in linhas)
    fp = sum(li["decisao"] == "recusar" and li["esperado"] == "aceitar" for li in linhas)
    fn = sum(li["decisao"] == "aceitar" and li["esperado"] == "recusar" for li in linhas)
    por_mod = defaultdict(list)
    for li in linhas:
        por_mod[li["modalidade"]].append(li)
    tabela = {}
    for mod, ls in por_mod.items():
        aceitas = [li for li in ls if li["decisao"] == "aceitar"]
        soma = lambda k, aceitas=aceitas: sum(li.get(k, 0) for li in aceitas)  # noqa: E731
        tabela[mod] = dict(
            esperado=ls[0]["esperado"], documentos=len(ls), aceitas=len(aceitas),
            cer=round(sum(li["cer"] for li in aceitas) / len(aceitas), 4) if aceitas else None,
            wer=round(sum(li["wer"] for li in aceitas) / len(aceitas), 4) if aceitas else None,
            cer_forcado=(round(sum(li["cer_forcado"] for li in ls if "cer_forcado" in li)
                               / max(1, sum("cer_forcado" in li for li in ls)), 4)
                         if any("cer_forcado" in li for li in ls) else None),
            tipo=f"{soma('tipo_ok')}/{len(aceitas)}", resultado=f"{soma('resultado_ok')}/{len(aceitas)}",
            pedidos=f"{soma('pedidos_ok')}/{soma('pedidos_esperados')}", pedidos_trocados=soma("pedidos_trocados"),
            artigos=f"{soma('artigos_ok')}/{soma('artigos_esperados')}", nomes_vazados=soma("nomes_vazados"),
            ms_por_pagina=round(sum(li["ms"] / li["paginas"] for li in ls) / len(ls)),
            motivos=sorted({m for li in ls for m in li["motivos"]}),
        )
    return dict(recusa=dict(verdadeiros=vp, falsos_positivos=fp, falsos_negativos=fn,
                            precisao=round(vp / (vp + fp), 3) if vp + fp else None,
                            recall=round(vp / (vp + fn), 3) if vp + fn else None),
                por_modalidade=tabela)


def relatorio_md(r: dict) -> str:
    s = r["resumo"]
    rec = s["recusa"]
    out = [f"# Leitor multimodal — conjunto sintético ({r['data']})", "",
           f"Gerado por `python -m avaliacao.multimodal.avaliar_leitura` · conjunto `{r['conjunto']}` (semente {r['semente']}) · "
           "4 documentos fictícios, 1 ou 2 páginas. Referência do CER/WER: texto do PDF nativo lido pelo próprio leitor.",
           "",
           f"**Recusa de foto ruim:** precisão {rec['precisao']}, recall {rec['recall']} "
           f"({rec['verdadeiros']} recusas corretas, {rec['falsos_positivos']} fotos boas recusadas, "
           f"{rec['falsos_negativos']} fotos ruins aceitas).", "",
           "| Modalidade | Esperado | Aceitas | CER | WER | CER se forçado | Tipo | Resultado | Pedidos | Trocados | Artigos | "
           "Nomes vazados | ms/página | Motivos |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for mod, t in s["por_modalidade"].items():
        f = lambda v: "—" if v is None else f"{v:.3f}"  # noqa: E731
        out.append(f"| {mod} | {t['esperado']} | {t['aceitas']}/{t['documentos']} | {f(t['cer'])} | {f(t['wer'])} | "
                   f"{f(t['cer_forcado'])} | {t['tipo']} | {t['resultado']} | {t['pedidos']} | {t['pedidos_trocados']} | "
                   f"{t['artigos']} | {t['nomes_vazados']} | {t['ms_por_pagina']} | {', '.join(t['motivos']) or '—'} |")
    erros = [li for li in r["linhas"] if li["decisao"] != li["esperado"]]
    if erros:
        out += ["", "## Decisões erradas", ""]
        out += [f"- `{li['documento']}` · {li['modalidade']}: {li['decisao']} (esperado {li['esperado']}); "
                f"motivos {li['motivos'] or '—'}; CER {li.get('cer', li.get('cer_forcado'))}" for li in erros]
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--conjunto", type=Path, default=CONJUNTO)
    ap.add_argument("--sufixo", default="")
    a = ap.parse_args()
    r = avaliar(a.conjunto)
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    base = RESULTADOS / f"{r['data']}_leitor_sintetico{a.sufixo}"
    (base.parent / (base.name + ".json")).write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    (base.parent / (base.name + ".md")).write_text(relatorio_md(r), encoding="utf-8")
    print("\n" + relatorio_md(r))


if __name__ == "__main__":
    main()
