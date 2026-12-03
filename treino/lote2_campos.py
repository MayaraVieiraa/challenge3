"""Segundo lote do extrator de campos (issue #15): pré-anotado pelo extrator, para revisão humana campo a campo.

    uv run --group treino python -m treino.lote2_campos gerar [--docs 30]
    uv run --group treino python -m treino.lote2_campos pontuar

Os campos com metadado do RepoJus (número, relator, data) já são medidos em `treino.extrator_campos`. Este lote cobre
os **outros seis** (classe, órgão julgador, papéis das partes, quem recorreu, valores e pedidos), que até aqui só
tinham cobertura. Cada linha traz o valor previsto e o trecho onde conferir, já mascarado (RNF01); quem revisa
preenche `correto` (sim / nao / parcial) e, se não, `valor_correto`. Sem dupla anotação (decisão 0015): o resultado
é rótulo prata revisado, declarado assim no relatório.

Divisão por processo: só o teste, com semente própria (não repete a amostra do `extrator_campos`).
Saída: `dados/output/extrator/lote2_campos_para_revisar.csv` (fora do Git) e, depois da revisão,
`treino/relatorios/extrator_campos_lote2.{json,md}`.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
from pathlib import Path

from treino.comum import RAIZ, RELATORIOS, salvar_json

# Fora do Git (dados/output): mesmo mascarado, o trecho é texto de processo real. No Git só as métricas agregadas.
ARQUIVO = RAIZ / "dados" / "output" / "extrator" / "lote2_campos_para_revisar.csv"
CAMPOS = ("classe", "orgao_julgador", "papeis_partes", "recorrentes", "valores_citados", "pedidos")
COLUNAS = ("doc", "campo", "previsto", "onde_conferir", "correto", "valor_correto", "revisor")
SEMENTE = 23


_LINHA_DE_PESSOA = re.compile(
    r"^\s*(RECORRENTE|RECORRID[OA]|AGRAVANTE|AGRAVAD[OA]|EMBARGANTE|EMBARGAD[OA]|IMPETRANTE|IMPETRAD[OA]|ADVOGAD[OA]"
    r"|RECLAMANTE|RECLAMAD[OA]|AUTOR[A]?|R[ÉE]U?|TERCEIR[OA] INTERESSAD[OA]|PROCURADOR[A]?|PERITO|ORIGEM)S?\s*:.*$",
    re.I | re.M)


def _so_papeis(trecho: str) -> str:
    """Linha de parte, advogado ou origem vira só o rótulo: o papel basta para conferir o campo (RNF01)."""
    trecho = _LINHA_DE_PESSOA.sub(lambda m: f"{m.group(1).upper()}: [OMITIDO]", trecho)
    return re.sub(r"\bOAB\s*:?\s*[A-Z]{2}\s*\d+", "OAB: [OAB]", trecho)


def _onde(campo: str, texto: str, previsto: str | None) -> str:
    """Trecho curto onde o revisor confere o campo (cabeçalho, ementa ou o contexto de cada valor)."""
    from worker.modelos.extrator_campos import cabecalho, ementa

    cab = cabecalho(texto)
    if campo == "classe":  # só a linha do número do processo, que traz a classe; sem texto livre do cabeçalho
        return next((" ".join(x.split()) for x in cab.splitlines() if re.search(r"PROCESSO", x, re.I)), "")[:300]
    if campo == "orgao_julgador":
        m = re.search(r"[^\n]{0,60}\b(?:\dª|PRIMEIRA|SEGUNDA|TERCEIRA)\s*TURMA\b[^\n]{0,40}|TRIBUNAL PLENO", texto[:6000], re.I)
        return " ".join(m.group(0).split()) if m else "(turma não aparece no início do acórdão)"
    if campo == "papeis_partes":  # só os rótulos que aparecem, nunca o nome que vem depois deles
        return ", ".join(m.group(1).upper() for m in _LINHA_DE_PESSOA.finditer(cab)) or "(sem rótulos de parte)"
    if campo == "pedidos":
        return ementa(texto)[:900]
    if campo == "valores_citados":
        trechos = [texto[max(0, m.start() - 80):m.end() + 40] for m in re.finditer(r"R\$\s?\d", texto)][:5]
        return " […] ".join(" ".join(t.split()) for t in trechos)
    m = re.search(r"recurso (?:ordin[áa]rio )?(?:interposto )?(?:d[oa]s?|pel[oa]s?) \w+", texto[:40000], re.I)
    return " ".join(texto[max(0, m.start() - 150):m.end() + 150].split()) if m else texto[:400]


def gerar(docs: int) -> int:
    import pandas as pd

    from treino.classificador_tipo import baixar, divisao
    from worker.leitura.extracao import mascarar_documento, nomes_rotulados
    from worker.modelos.extrator_campos import como_dict, extrair

    df = pd.read_parquet(baixar(), columns=["processo", "texto_integral"])
    df = df[df.processo.map(divisao) == "teste"].sample(n=docs, random_state=SEMENTE)
    linhas = []
    for _, d in df.iterrows():
        texto = d.texto_integral
        previsto = como_dict(extrair(texto))
        doc = hashlib.sha256(str(d.processo).encode()).hexdigest()[:10]  # sem o número do processo na planilha
        nomes = nomes_rotulados(texto)
        for campo in CAMPOS:
            onde, _ = mascarar_documento(_so_papeis(_onde(campo, texto, previsto[campo])), nomes)
            linhas.append(dict(doc=doc, campo=campo, previsto=previsto[campo] or "(não identificado)",
                               onde_conferir=onde, correto="", valor_correto="", revisor=""))
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    with ARQUIVO.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS)
        w.writeheader()
        w.writerows(linhas)
    return len(linhas)


def pontuar(arquivo: Path = ARQUIVO) -> dict:
    """Acerto por campo nas linhas revisadas. `parcial` conta à parte (ex.: 3 de 4 pedidos certos)."""
    por: dict[str, dict[str, int]] = {}
    for r in csv.DictReader(arquivo.open(encoding="utf-8")):
        resp = r["correto"].strip().lower().replace("não", "nao")
        if resp not in ("sim", "nao", "parcial"):
            continue
        c = por.setdefault(r["campo"], {"sim": 0, "nao": 0, "parcial": 0, "nao_identificado_certo": 0})
        c[resp] += 1
        if resp == "sim" and r["previsto"] == "(não identificado)":
            c["nao_identificado_certo"] += 1
    res = {}
    for campo, c in por.items():
        n = c["sim"] + c["nao"] + c["parcial"]
        res[campo] = dict(revisados=n, acerto=round(c["sim"] / n, 3), parcial=round(c["parcial"] / n, 3),
                          errado=round(c["nao"] / n, 3), contagens=c)
    return {"referencia": "prata revisada (uma pessoa, decisão 0015)", "campos": res}


def markdown(rel: dict) -> str:
    lin = ["# Extrator de campos — lote 2 revisado", "", f"Referência: {rel['referencia']}.", "",
           "| Campo | Revisados | Acerto | Parcial | Errado |", "|---|---:|---:|---:|---:|"]
    for campo, r in rel["campos"].items():
        lin.append(f"| {campo} | {r['revisados']} | {r['acerto']:.3f} | {r['parcial']:.3f} | {r['errado']:.3f} |")
    return "\n".join(lin) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gerar")
    g.add_argument("--docs", type=int, default=30)
    sub.add_parser("pontuar")
    a = ap.parse_args()
    if a.cmd == "gerar":
        print(f"{gerar(a.docs)} linhas em {ARQUIVO}")
    else:
        rel = pontuar()
        if not rel["campos"]:
            print("nenhuma linha revisada ainda (coluna `correto`: sim, nao ou parcial)")
            return
        salvar_json(rel, RELATORIOS / "extrator_campos_lote2.json")
        (RELATORIOS / "extrator_campos_lote2.md").write_text(markdown(rel), encoding="utf-8")
        print(markdown(rel))


if __name__ == "__main__":
    main()
