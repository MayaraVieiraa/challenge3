"""Índice jurídico único `corpus_juridico` (decisão 0001): carga de um lote, regressão e promoção.

Ciclo de uma atualização jurídica (manual, "Atualização jurídica"):

    lote → versão **candidata** na tabela → **regressão** (a fonte esperada das perguntas da bateria continua sendo
    recuperada) → **Curadoria aprova** → `promover` (candidata vira em_uso; a antiga vira histórico)

A carga roda pela fila `ingestao_juridica` (`worker.pipelines.ingerir_lote`) ou pela linha de comando:

    uv run --group worker python -m worker.ingestao.corpus_juridico ingerir [--lote recorte-demo]
    uv run --group worker python -m worker.ingestao.corpus_juridico estado
    uv run --group worker python -m worker.ingestao.corpus_juridico promover <versao> --aprovado-por "<nome>"

Os embeddings reaproveitam o cache do buscador local (`dados/output/cache_buscador_local/<versao>.npy`); sem cache,
são gerados com o BGE-M3 (uma vez). A promoção nunca é automática: o Airflow e a fila param na candidata.
"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from comum.log import registrador

log = registrador("worker.ingestao.corpus_juridico")

RAIZ = Path(__file__).resolve().parents[2]
PERGUNTAS = RAIZ / "avaliacao" / "agentes" / "perguntas_demo.jsonl"
TIPOS = ("lei", "sumula", "oj", "ementa")
LOTES = ("recorte-demo",)


@dataclass
class Lote:
    versao: str
    docs: list[dict]
    vetores: Any  # numpy (n, 1024) float32, normalizado


@dataclass
class Regressao:
    versao: str
    recall_candidata: float
    recall_em_uso: float | None
    por_tipo: dict[str, int]
    falhas: list[str] = field(default_factory=list)

    @property
    def aprovada(self) -> bool:
        """Não perde fonte esperada em relação à versão em uso e traz lei e jurisprudência."""
        tipos_ok = self.por_tipo.get("lei", 0) > 0 and any(self.por_tipo.get(t, 0) > 0 for t in TIPOS[1:])
        return tipos_ok and (self.recall_em_uso is None or self.recall_candidata >= self.recall_em_uso)


def _url(database_url: str | None = None) -> str:
    url = database_url or os.environ["DATABASE_URL"]
    return url.replace("postgresql+psycopg://", "postgresql://")


def conectar(database_url: str | None = None):
    import psycopg
    from pgvector.psycopg import register_vector

    c = psycopg.connect(_url(database_url), autocommit=True)
    register_vector(c)
    return c


# --- lote -------------------------------------------------------------------------------------------------------
def montar_lote(lote: str = "recorte-demo", device: str | None = None) -> Lote:
    """Trechos do lote e seus vetores. A versão junta a data e o hash dos ids (mesmo lote, mesma versão no dia)."""
    import numpy as np

    from worker.evidencia.agentes.buscadores import CACHE, docs_locais, versao_local
    from worker.evidencia.agentes.montagem import JURISPRUDENCIA_PADRAO

    if lote not in LOTES:
        raise ValueError(f"lote desconhecido: {lote} (conhecidos: {', '.join(LOTES)})")
    docs = docs_locais(jurisprudencia=JURISPRUDENCIA_PADRAO)
    chave = versao_local(docs)
    cache = CACHE / f"{chave}.npy"
    if cache.exists():
        vetores = np.load(cache)
    else:
        from sentence_transformers import SentenceTransformer

        log.info("gerando embeddings do lote", extra={"lote": lote, "trechos": len(docs)})
        enc = SentenceTransformer("BAAI/bge-m3", device=device)
        enc.max_seq_length = 512
        vetores = enc.encode([d["fonte"] + "\n" + d["texto"] for d in docs], batch_size=16,
                             normalize_embeddings=True, convert_to_numpy=True).astype("float32")
        CACHE.mkdir(parents=True, exist_ok=True)
        np.save(cache, vetores)
    if len(vetores) != len(docs):
        raise ValueError(f"cache de embeddings com {len(vetores)} vetores para {len(docs)} trechos")
    return Lote(versao=f"{date.today():%Y-%m-%d}-{chave.split(':')[1]}", docs=docs, vetores=vetores)


def linhas(lote: Lote) -> list[tuple]:
    """(id, versao, tipo_fonte, fonte, referencia, texto, vetor) para a tabela. `referencia` é a citação mostrada
    ("CLT, Art. 477"); `fonte` é a origem do texto (URL do Planalto para lei, versão do recorte para jurisprudência)."""
    if len(lote.vetores) != len(lote.docs):
        raise ValueError(f"{len(lote.vetores)} vetores para {len(lote.docs)} trechos")
    saida = []
    for d, v in zip(lote.docs, lote.vetores, strict=True):
        tipo = d["tipo_fonte"] if d["tipo_fonte"] in TIPOS else "ementa"
        saida.append((d["id"], lote.versao, tipo, d.get("origem") or d.get("versao") or "recorte-demo",
                      d["fonte"], d["texto"], v))
    return saida


def gravar_candidata(conexao, lote: Lote) -> int:
    """Grava o lote como candidata. Reexecutar no mesmo dia não duplica (PK id + versao)."""
    with conexao.cursor() as cur, conexao.transaction():
        cur.executemany(
            "INSERT INTO corpus_juridico (id, versao, estado, tipo_fonte, fonte, referencia, texto, embedding) "
            "VALUES (%s, %s, 'candidata', %s, %s, %s, %s, %s) ON CONFLICT (id, versao) DO NOTHING", linhas(lote))
    return len(lote.docs)


# --- leitura ----------------------------------------------------------------------------------------------------
def ler_versao(conexao, versao: str | None = None) -> tuple[str, list[dict], Any] | None:
    """Docs e vetores de uma versão (padrão: a em uso, sem revogados), no formato do BuscadorLocal."""
    import numpy as np

    if versao is None:
        linha = conexao.execute("SELECT versao FROM corpus_juridico WHERE estado = 'em_uso' LIMIT 1").fetchone()
        if linha is None:
            return None
        versao = linha[0]
    rows = conexao.execute(
        "SELECT id, tipo_fonte, referencia, texto, fonte, embedding FROM corpus_juridico "
        "WHERE versao = %s AND (vigencia_fim IS NULL OR vigencia_fim > current_date) ORDER BY id", (versao,)).fetchall()
    if not rows:
        return None
    docs = [dict(id=r[0], tipo_fonte=r[1], fonte=r[2], texto=r[3], versao=f"corpus_juridico:{versao}", origem=r[4])
            for r in rows]
    return versao, docs, np.stack([np.asarray(_lista(r[5]), dtype="float32") for r in rows])


def _lista(vetor):
    """pgvector devolve `Vector`; numpy quer sequência."""
    return vetor.to_list() if hasattr(vetor, "to_list") else vetor


def buscador_em_uso(database_url: str | None = None, **kw):
    """BuscadorLocal sobre a versão em uso da tabela. RuntimeError se nenhuma versão foi promovida ainda."""
    from worker.evidencia.agentes.buscadores import BuscadorLocal

    with conectar(database_url) as c:
        lido = ler_versao(c)
    if lido is None:
        raise RuntimeError("corpus_juridico sem versão em uso: rode `ingerir` e `promover` (Curadoria aprova)")
    versao, docs, vetores = lido
    return BuscadorLocal(docs=docs, vetores=vetores, versao=f"corpus_juridico:{versao}", **kw)


def estado(conexao) -> list[tuple]:
    return conexao.execute("SELECT versao, estado, tipo_fonte, count(*) FROM corpus_juridico "
                           "GROUP BY 1, 2, 3 ORDER BY 1 DESC, 3").fetchall()


# --- regressão e promoção ---------------------------------------------------------------------------------------
def _recall(buscador, casos: list[dict]) -> tuple[float, list[str]]:
    """Fração das perguntas com fonte esperada em que o artigo esperado vem entre os trechos entregues."""
    from avaliacao.configuracoes.rodar import _art

    falhas, n = [], 0
    for c in casos:
        esperado = _art(c.get("fonte_esperada"))
        if not esperado:
            continue
        n += 1
        if not any(_art(t.fonte) == esperado for t in buscador.buscar(c["pergunta"])):
            falhas.append(c["id"])
    return (1 - len(falhas) / n if n else 1.0), falhas


def regressao(conexao, versao: str, device: str | None = None, usar_reranker: bool = False) -> Regressao:
    """Compara a candidata com a versão em uso na bateria de perguntas, com a mesma busca (sem reranker por padrão:
    mede o índice, não o reranker, e roda em poucos minutos na CPU)."""
    from worker.evidencia.agentes.buscadores import BuscadorLocal

    casos = [json.loads(x) for x in PERGUNTAS.read_text(encoding="utf-8").splitlines() if x.strip()]
    lido = ler_versao(conexao, versao)
    if lido is None:
        raise ValueError(f"versão {versao} não existe na tabela")
    _, docs, vetores = lido
    candidata = BuscadorLocal(docs=docs, vetores=vetores, versao=versao, device=device, usar_reranker=usar_reranker)
    rc, falhas = _recall(candidata, casos)
    ru = None
    em_uso = ler_versao(conexao)
    if em_uso is not None and em_uso[0] != versao:
        atual = BuscadorLocal(docs=em_uso[1], vetores=em_uso[2], versao=em_uso[0], device=device,
                              usar_reranker=usar_reranker)
        atual.encoder = candidata.encoder  # mesmo BGE-M3: não carrega duas vezes
        ru, _ = _recall(atual, casos)
    por_tipo = {t: sum(d["tipo_fonte"] == t for d in docs) for t in TIPOS}
    return Regressao(versao=versao, recall_candidata=round(rc, 3), recall_em_uso=None if ru is None else round(ru, 3),
                     por_tipo=por_tipo, falhas=falhas)


def promover(conexao, versao: str, aprovado_por: str) -> None:
    """Candidata → em_uso; a em uso → histórico. Só com o nome de quem aprovou (Curadoria)."""
    if not aprovado_por.strip():
        raise ValueError("a promoção exige quem aprovou (Curadoria)")
    with conexao.transaction():
        n = conexao.execute("SELECT count(*) FROM corpus_juridico WHERE versao = %s AND estado = 'candidata'",
                            (versao,)).fetchone()[0]
        if n == 0:
            raise ValueError(f"nenhuma candidata com a versão {versao}")
        conexao.execute("UPDATE corpus_juridico SET estado = 'historico' WHERE estado = 'em_uso'")
        conexao.execute("UPDATE corpus_juridico SET estado = 'em_uso' WHERE versao = %s", (versao,))
    log.info("corpus_juridico promovido", extra={"versao": versao, "aprovado_por": aprovado_por, "trechos": n})


def ingerir(lote: str = "recorte-demo", database_url: str | None = None, device: str | None = None,
            ao_avancar=None) -> Regressao:
    """Lote → candidata → regressão. `ao_avancar(etapa)` informa o progresso (a fila publica como Status)."""
    avancar = ao_avancar or (lambda etapa: None)
    avancar("lendo")
    dados = montar_lote(lote, device=device)
    with conectar(database_url) as c:
        avancar("escrevendo")
        gravar_candidata(c, dados)
        avancar("verificando")
        return regressao(c, dados.versao, device=device)


def resumo(r: Regressao) -> str:
    uso = "sem versão em uso" if r.recall_em_uso is None else f"em uso {r.recall_em_uso:.3f}"
    tipos = ", ".join(f"{t}={n}" for t, n in r.por_tipo.items() if n)
    return (f"versão {r.versao}: recall da fonte esperada {r.recall_candidata:.3f} ({uso}); {tipos}; "
            f"regressão {'APROVADA' if r.aprovada else 'REPROVADA'}"
            + (f"; perdeu: {', '.join(r.falhas)}" if r.falhas else ""))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("ingerir")
    i.add_argument("--lote", default="recorte-demo", choices=LOTES)
    sub.add_parser("estado")
    p = sub.add_parser("promover")
    p.add_argument("versao")
    p.add_argument("--aprovado-por", required=True)
    a = ap.parse_args()
    if a.cmd == "ingerir":
        print(resumo(ingerir(a.lote, device=os.getenv("DISPOSITIVO") or None)))
    elif a.cmd == "estado":
        with conectar() as c:
            for linha in estado(c) or [("—", "tabela vazia", "", 0)]:
                print(*linha, sep="\t")
    else:
        with conectar() as c:
            promover(c, a.versao, a.aprovado_por)
        print(f"{a.versao} em uso (aprovado por {a.aprovado_por})")


if __name__ == "__main__":
    main()
