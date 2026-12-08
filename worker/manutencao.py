"""Limpeza do armazenamento S3 (RNF01), agendada pelo Airflow (`lexai_manutencao`):

- bucket de entrada: o worker apaga a cópia ao terminar; sobra só quando a tarefa falhou de vez. Tudo com mais de
  `HORAS_ENTRADA` horas sai;
- bucket de originais (opt-in de guarda, #33): sai o que passou de `PRAZO_GUARDA_DIAS`;
- banco (`DATABASE_URL`): saem os trechos do usuário com `expira_em` vencido e as sessões expiradas, e a tarefa
  deixa de apontar para o original que acabou de ser apagado. Resultados e tarefas não têm prazo próprio e ficam até
  a pessoa usar "apagar meus dados".

    python -m worker.manutencao [--simular]
"""
from __future__ import annotations

import argparse
import os
from datetime import UTC, datetime, timedelta

HORAS_ENTRADA = 24


def vencidos(objetos, agora: datetime, limite: timedelta) -> list[str]:
    """Nomes dos objetos com `last_modified` mais antigo que `agora - limite`."""
    return [o.object_name for o in objetos if o.last_modified is not None and agora - o.last_modified > limite]


def limpar(cliente, simular: bool = False, agora: datetime | None = None,
           originais_apagados: list[str] | None = None) -> dict[str, int]:
    """Apaga os objetos vencidos. Se `originais_apagados` vier, recebe as chaves removidas do bucket de originais."""
    agora = agora or datetime.now(UTC)
    regras = {os.getenv("MINIO_BUCKET_ENTRADA", "entrada"): timedelta(hours=HORAS_ENTRADA),
              os.getenv("MINIO_BUCKET_ORIGINAIS", "originais"): timedelta(days=int(os.getenv("PRAZO_GUARDA_DIAS", "30")))}
    bucket_originais = os.getenv("MINIO_BUCKET_ORIGINAIS", "originais")
    apagados = {}
    for bucket, limite in regras.items():
        if not cliente.bucket_exists(bucket):
            apagados[bucket] = 0
            continue
        nomes = vencidos(cliente.list_objects(bucket, recursive=True), agora, limite)
        if not simular:
            for n in nomes:
                cliente.remove_object(bucket, n)
            if bucket == bucket_originais and originais_apagados is not None:
                originais_apagados.extend(nomes)
        apagados[bucket] = len(nomes)
    return apagados


def limpar_banco(conn, simular: bool = False, agora: datetime | None = None,
                 originais_apagados: list[str] | None = None) -> dict[str, int]:
    """Remove do banco o que tem prazo vencido. `conn`: conexão psycopg (execute devolve cursor com rowcount)."""
    agora = agora or datetime.now(UTC)
    regras = {
        "trechos_usuario": ("trechos_usuario WHERE expira_em IS NOT NULL AND expira_em < %s", (agora,)),
        "sessoes": ("sessoes WHERE expira_em < %s", (agora,)),
    }
    out = {}
    for nome, (onde, params) in regras.items():
        if simular:
            out[nome] = conn.execute(f"SELECT count(*) FROM {onde}", params).fetchone()[0]
        else:
            out[nome] = conn.execute(f"DELETE FROM {onde}", params).rowcount
    chaves = list(originais_apagados or [])
    if chaves and not simular:
        out["tarefas_sem_original"] = conn.execute(
            "UPDATE tarefas SET original_chave = NULL WHERE original_chave = ANY(%s)", (chaves,)).rowcount
    else:
        out["tarefas_sem_original"] = 0
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simular", action="store_true", help="só conta, não apaga")
    a = ap.parse_args()
    originais: list[str] = []
    if os.getenv("MINIO_ENDPOINT"):
        from .armazenamento import _cliente

        print(limpar(_cliente(), simular=a.simular, originais_apagados=originais))
    else:
        print("MINIO_ENDPOINT vazio: nada a limpar no armazenamento (uploads em pasta temporária)")
    url = os.getenv("DATABASE_URL")
    if not url:
        print("DATABASE_URL vazio: nada a limpar no banco")
        return
    import psycopg

    url = url.replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url, connect_timeout=5) as conn:  # uma transação: ou limpa tudo, ou nada
        print(limpar_banco(conn, simular=a.simular, originais_apagados=originais))


if __name__ == "__main__":
    main()
