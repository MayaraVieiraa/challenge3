"""Lado do worker da entrega do arquivo (ver backend/armazenamento.py): baixa `minio://bucket/chave` para um arquivo
temporário e, ao fim, apaga a cópia de entrada."""
from __future__ import annotations

import contextlib
import os
import tempfile
from collections.abc import Iterator


def _cliente():
    from minio import Minio

    return Minio(os.environ["MINIO_ENDPOINT"], access_key=os.getenv("MINIO_ROOT_USER", ""),
                 secret_key=os.getenv("MINIO_ROOT_PASSWORD", ""), secure=os.getenv("MINIO_SEGURO", "false") == "true")


@contextlib.contextmanager
def arquivo_local(referencia: str, guardar: bool, ultima_tentativa: bool = True) -> Iterator[str]:
    """Caminho local do arquivo enquanto o bloco roda. Sem opt-in (`guardar=False`) a entrada é apagada no fim.

    Se o bloco falhar e o RQ ainda for tentar de novo (`ultima_tentativa=False`), a entrada fica para a nova tentativa;
    ela é apagada quando a tarefa termina bem ou na última falha.
    """
    if not referencia.startswith("minio://"):
        sucesso = False
        try:
            yield referencia
            sucesso = True
        finally:
            if not guardar and (sucesso or ultima_tentativa) and os.path.exists(referencia):
                os.remove(referencia)  # sem opt-in, o original é descartado (RNF01)
        return
    bucket, chave = referencia.removeprefix("minio://").split("/", 1)
    cli = _cliente()
    fd, caminho = tempfile.mkstemp(suffix=os.path.splitext(chave)[1])
    os.close(fd)
    sucesso = False
    try:
        cli.fget_object(bucket, chave, caminho)
        yield caminho
        sucesso = True
    finally:
        os.remove(caminho)
        if not guardar and (sucesso or ultima_tentativa):
            cli.remove_object(bucket, chave)
