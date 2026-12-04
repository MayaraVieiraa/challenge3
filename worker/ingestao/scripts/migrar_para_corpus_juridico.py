"""Migra registros dos três schemas legados para a tabela única `corpus_juridico` (Decisão 0001).

Copia legislação (`lex_clt`), jurisprudência (`lex_jurisprudencia`) e precedentes (`lex_precedentes`) como versão
candidata e, com `--promover`, atualiza `em_uso -> historico` e promove a nova versão em transação única.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from worker.evidencia.recuperador import VERSAO_LEGISLACAO, VERSOES_LEGISLACAO  # noqa: E402


def migrar_para_corpus_juridico(
    conexao,
    *,
    versao: str = VERSAO_LEGISLACAO,
    promover: bool = False,
) -> dict[str, int]:
    """Copia os dados ativos dos schemas legados para `corpus_juridico` de forma idempotente."""
    estado_inicial = "candidata"
    leg_d, leg_a = VERSOES_LEGISLACAO[versao]
    contagens = {"lei": 0, "ementa": 0, "precedentes": 0}

    # 1. Legislação (D para busca + texto_entrega do artigo A)
    if _tabela_existe(conexao, "lex_clt.chunk_embeddings"):
        artigos_rows = conexao.execute(
            "SELECT article_id, text_content FROM lex_clt.chunk_embeddings WHERE dataset_id = %s",
            (leg_a,),
        ).fetchall()
        artigos_a = {aid: txt for aid, txt in artigos_rows}
        chunks = conexao.execute(
            "SELECT chunk_id, article_id, text_content, metadata, embedding "
            "FROM lex_clt.chunk_embeddings WHERE dataset_id = %s",
            (leg_d,),
        ).fetchall()
        for cid, aid, texto, meta, emb in chunks:
            meta_d = dict(meta or {})
            ref = meta_d.get("artigo_ref") or meta_d.get("caminho_relativo") or str(aid)
            fonte = meta_d.get("caminho_relativo") or "legislacao"
            conexao.execute(
                "INSERT INTO corpus_juridico "
                "(id, unidade_id, versao, estado, tipo_fonte, fonte, referencia, texto, texto_entrega, "
                "metadata, embedding) "
                "VALUES (%s, %s, %s, %s, 'lei', %s, %s, %s, %s, %s::jsonb, %s) "
                "ON CONFLICT (id, versao) DO NOTHING",
                (
                    f"lei:{cid}",
                    str(aid),
                    versao,
                    estado_inicial,
                    str(fonte),
                    str(ref),
                    texto,
                    artigos_a.get(aid, texto),
                    json.dumps(meta_d, ensure_ascii=False),
                    emb,
                ),
            )
            contagens["lei"] += 1

    # 2. Jurisprudência
    if _tabela_existe(conexao, "lex_jurisprudencia.embeddings"):
        ds = conexao.execute(
            "SELECT dataset_id FROM lex_jurisprudencia.datasets WHERE estado = 'validado' LIMIT 1"
        ).fetchone()
        if ds:
            rows = conexao.execute(
                "SELECT chunk_id, registro_id, texto, metadata, embedding "
                "FROM lex_jurisprudencia.embeddings WHERE dataset_id = %s",
                (ds[0],),
            ).fetchall()
            for cid, rid, texto, meta, emb in rows:
                meta_d = dict(meta or {})
                tribunal = meta_d.get("tribunal") or "jurisprudencia"
                ref = meta_d.get("processo_cnj") or str(rid)
                conexao.execute(
                    "INSERT INTO corpus_juridico "
                    "(id, unidade_id, versao, estado, tipo_fonte, fonte, referencia, texto, texto_entrega, "
                    "metadata, embedding) "
                    "VALUES (%s, %s, %s, %s, 'ementa', %s, %s, %s, %s, %s::jsonb, %s) "
                    "ON CONFLICT (id, versao) DO NOTHING",
                    (
                        f"ementa:{cid}",
                        str(rid),
                        versao,
                        estado_inicial,
                        str(tribunal),
                        str(ref),
                        texto,
                        texto,
                        json.dumps(meta_d, ensure_ascii=False),
                        emb,
                    ),
                )
                contagens["ementa"] += 1

    # 3. Precedentes do TST
    if _tabela_existe(conexao, "lex_precedentes.embeddings"):
        ds = conexao.execute(
            "SELECT dataset_id FROM lex_precedentes.datasets WHERE estado = 'validado' LIMIT 1"
        ).fetchone()
        if ds:
            regs = {
                r[0]: r[1]
                for r in conexao.execute(
                    "SELECT registro_id, dados FROM lex_precedentes.registros WHERE dataset_id = %s",
                    (ds[0],),
                ).fetchall()
            }
            rows = conexao.execute(
                "SELECT chunk_id, registro_id, texto, metadata, embedding "
                "FROM lex_precedentes.embeddings WHERE dataset_id = %s",
                (ds[0],),
            ).fetchall()
            for cid, rid, texto, meta, emb in rows:
                reg = dict(regs.get(rid) or {})
                meta_d = {**dict(meta or {}), **reg}
                tipo_raw = reg.get("tipo") or "sumula"
                tipo_fonte = (
                    "oj"
                    if "orientacao" in tipo_raw
                    else ("tema_repetitivo" if "tema" in tipo_raw else "sumula")
                )
                situacao = reg.get("situacao", "vigente")
                if situacao not in ("vigente", "tese_fixada", "afetado_sem_tese"):
                    continue
                ref = reg.get("nome_citacao") or str(rid)
                texto_ent = reg.get("texto_busca") or reg.get("texto") or texto
                conexao.execute(
                    "INSERT INTO corpus_juridico "
                    "(id, unidade_id, versao, estado, tipo_fonte, fonte, referencia, texto, texto_entrega, "
                    "metadata, embedding) "
                    "VALUES (%s, %s, %s, %s, %s, 'TST', %s, %s, %s, %s::jsonb, %s) "
                    "ON CONFLICT (id, versao) DO NOTHING",
                    (
                        f"prec:{cid}",
                        str(rid),
                        versao,
                        estado_inicial,
                        tipo_fonte,
                        str(ref),
                        texto,
                        texto_ent,
                        json.dumps(meta_d, ensure_ascii=False),
                        emb,
                    ),
                )
                contagens["precedentes"] += 1

    if promover:
        promover_versao(conexao, versao)

    return contagens


def importar_sqlite_local(
    conexao,
    sqlite_path: Path,
    artigos_json_path: Path,
    *,
    versao: str = "local_bge_m3_5284",
    promover: bool = False,
) -> int:
    """Importa os 5.284 embeddings BGE-M3 do SQLite local do buscador para `corpus_juridico`."""
    import sqlite3

    import numpy as np

    registros = json.loads(artigos_json_path.read_text(encoding="utf-8"))
    por_unidade = {str(r["artigo_id"]): r for r in registros}

    with sqlite3.connect(sqlite_path) as sconn:
        vetores_rows = sconn.execute("SELECT unidade, vetor FROM vetores ORDER BY posicao").fetchall()

    inseridos = 0
    for unidade, blob in vetores_rows:
        reg = por_unidade.get(str(unidade))
        if not reg:
            continue
        vec = np.frombuffer(blob, dtype="<f4")
        if vec.shape != (1024,):
            raise ValueError(f"Dimensão inesperada do vetor para {unidade}: {vec.shape}")
        texto = str(reg.get("texto_artigo_completo") or "").strip()
        if not texto:
            continue
        caminho = str(reg.get("caminho_relativo") or "legislacao")
        artigo_ref = str(reg.get("identificador_artigo") or unidade)
        meta = {
            "artigo_ref": artigo_ref,
            "caminho_relativo": caminho,
            "contexto": reg.get("caminho_hierarquico"),
            "status_declarado": reg.get("status_declarado"),
            "source": reg.get("source"),
            "date": reg.get("date"),
        }
        conexao.execute(
            "INSERT INTO corpus_juridico "
            "(id, unidade_id, versao, estado, tipo_fonte, fonte, referencia, texto, texto_entrega, "
            "metadata, embedding) "
            "VALUES (%s, %s, %s, 'candidata', 'lei', %s, %s, %s, %s, %s::jsonb, %s) "
            "ON CONFLICT (id, versao) DO NOTHING",
            (
                f"lei:{unidade}",
                str(unidade),
                versao,
                caminho,
                artigo_ref,
                texto,
                texto,
                json.dumps(meta, ensure_ascii=False),
                vec,
            ),
        )
        inseridos += 1

    if promover:
        promover_versao(conexao, versao)
    return inseridos


def promover_versao(conexao, versao: str) -> None:
    """Rebaixa a versão `em_uso` atual para `historico` e promove `versao` para `em_uso`."""
    conexao.execute(
        "UPDATE corpus_juridico SET estado = 'historico' WHERE estado = 'em_uso' AND versao <> %s",
        (versao,),
    )
    conexao.execute("UPDATE corpus_juridico SET estado = 'em_uso' WHERE versao = %s", (versao,))


def _tabela_existe(conexao, nome_completo: str) -> bool:
    return bool(conexao.execute("SELECT to_regclass(%s)", (nome_completo,)).fetchone()[0])


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description="Migra schemas legados ou SQLite local para corpus_juridico (Decisão 0001)."
    )
    ap.add_argument("--versao", default=VERSAO_LEGISLACAO)
    ap.add_argument("--promover", action="store_true", help="Promove a versão migrada para estado='em_uso'.")
    ap.add_argument("--database-url", default=os.getenv("DATABASE_URL", ""))
    ap.add_argument("--sqlite-local", type=Path, default=None, help="Cache SQLite local do buscador BGE-M3.")
    ap.add_argument("--artigos-json", type=Path, default=None, help="JSON legislacao_artigos_completos.json.")
    args = ap.parse_args(argv)
    db_url = args.database_url.strip()
    if not db_url:
        arq_env = ROOT / ".env"
        if arq_env.is_file():
            for linha in arq_env.read_text(encoding="utf-8").splitlines():
                linha = linha.strip()
                if not linha or linha.startswith("#") or "=" not in linha:
                    continue
                chave, valor = linha.split("=", 1)
                if chave.strip() == "DATABASE_URL":
                    db_url = valor.strip().strip("'\"")
                    break
    db_url = db_url.replace("postgresql+psycopg://", "postgresql://", 1)
    if not db_url:
        raise SystemExit("Informe --database-url ou configure DATABASE_URL.")
    import psycopg
    from pgvector.psycopg import register_vector

    with psycopg.connect(db_url, autocommit=False) as conn:
        register_vector(conn)
        if args.sqlite_local and args.artigos_json:
            qtd = importar_sqlite_local(
                conn,
                args.sqlite_local,
                args.artigos_json,
                versao=args.versao if args.versao != VERSAO_LEGISLACAO else "local_bge_m3_5284",
                promover=args.promover,
            )
            conn.commit()
            print(f"Importados do SQLite local para corpus_juridico (promover={args.promover}): {qtd}")
            return
        contagens = migrar_para_corpus_juridico(conn, versao=args.versao, promover=args.promover)
        conn.commit()
    print(f"Migrados para corpus_juridico (versao={args.versao}, promover={args.promover}): {contagens}")


if __name__ == "__main__":
    main()
