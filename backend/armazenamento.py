"""Entrega do arquivo enviado ao worker: objeto no MinIO (produção) ou arquivo temporário (desenvolvimento).

A fila leva só a referência: `minio://<bucket>/<chave>` ou o caminho local. O worker baixa, processa e apaga a cópia
de entrada; o original só fica guardado com o opt-in de guarda (#33), cifrado, em `ArmazenamentoOriginais`.
"""
from __future__ import annotations

import base64
import hashlib
import io
import tempfile
import uuid
from io import BytesIO
from pathlib import Path
from typing import Any

from .config import Config, config

TIPOS_ACEITOS = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
ASSINATURAS = {b"%PDF": ".pdf", b"\xff\xd8\xff": ".jpg", b"\x89PNG": ".png", b"RIFF": ".webp"}


class ArquivoRecusado(ValueError):
    pass


def extensao(dados: bytes) -> str:
    """Pelo conteúdo, não pelo nome nem pelo Content-Type declarado."""
    for assinatura, ext in ASSINATURAS.items():
        if dados.startswith(assinatura):
            return ext
    raise ArquivoRecusado("tipo de arquivo não aceito: envie PDF ou foto (JPG, PNG, WebP)")


def guardar_entrada(dados: bytes, cfg: Config = config) -> str:
    if len(dados) > cfg.upload_max_mb * 2**20:
        raise ArquivoRecusado(f"arquivo maior que {cfg.upload_max_mb} MB")
    ext = extensao(dados)
    if cfg.minio_endpoint:
        from minio import Minio

        cliente = Minio(cfg.minio_endpoint, access_key=cfg.minio_root_user, secret_key=cfg.minio_root_password,
                        secure=cfg.minio_seguro)
        if not cliente.bucket_exists(cfg.minio_bucket_entrada):
            cliente.make_bucket(cfg.minio_bucket_entrada)
        chave = f"{uuid.uuid4().hex}{ext}"
        cliente.put_object(cfg.minio_bucket_entrada, chave, io.BytesIO(dados), len(dados))
        return f"minio://{cfg.minio_bucket_entrada}/{chave}"
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:  # nome do usuário não vai para o disco
        tmp.write(dados)
    return tmp.name

def _derivar_chave(segredo: str) -> bytes:
    return hashlib.sha256(segredo.encode("utf-8")).digest()


def _fernet(chave: str):
    from cryptography.fernet import Fernet

    return Fernet(base64.urlsafe_b64encode(_derivar_chave(chave)))


def cifrar_bytes(conteudo: bytes, chave: str) -> bytes:
    """Cifra (Fernet: AES-128-CBC + HMAC) antes de enviar ao MinIO. Sem chave não guarda: falha em vez de gravar aberto."""
    if not chave:
        raise ValueError("guarda do original sem chave de cifra (MINIO_CHAVE_CRIPTO ou SEGREDO_SESSAO)")
    return _fernet(chave).encrypt(conteudo)


def decifrar_bytes(conteudo: bytes, chave: str) -> bytes:
    if not chave:
        raise ValueError("sem chave de cifra para ler o original guardado")
    return _fernet(chave).decrypt(conteudo)


class ArmazenamentoOriginais:
    """Wrapper sobre MinIO para guardar originais com opt-in e apagar todos os objetos da conta."""

    def __init__(
        self,
        *,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket: str = "lexai-originais",
        secure: bool = False,
        chave_cripto: str = "",
        cliente: Any = None,
    ) -> None:
        self.bucket = bucket
        self.chave_cripto = chave_cripto
        if cliente is not None:
            self.cliente = cliente
        else:
            from minio import Minio

            self.cliente = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)
            if not self.cliente.bucket_exists(self.bucket):
                self.cliente.make_bucket(self.bucket)

    def guardar_original(self, conta_id: str, tarefa_id: str, caminho: str) -> str:
        """Cifra e envia o arquivo original para `<conta_id>/<tarefa_id>/<nome>`, retornando a chave."""
        if not conta_id or conta_id == "anonimo":
            raise ValueError("Opt-in de guarda exige conta autenticada.")
        arq = Path(caminho)
        return self.guardar_dados(conta_id, tarefa_id, arq.read_bytes(), arq.suffix)

    def guardar_dados(self, conta_id: str, tarefa_id: str, conteudo: bytes, extensao: str) -> str:
        """Como `guardar_original`, a partir dos bytes do envio. A chave não leva o nome que o usuário deu ao arquivo."""
        if not conta_id or conta_id == "anonimo":
            raise ValueError("Opt-in de guarda exige conta autenticada.")
        dados = cifrar_bytes(conteudo, self.chave_cripto)
        chave = f"{conta_id}/{tarefa_id}/original{extensao}"
        self.cliente.put_object(
            self.bucket,
            chave,
            BytesIO(dados),
            length=len(dados),
            content_type="application/octet-stream",
        )
        return chave

    def apagar_usuario(self, conta_id: str) -> int:
        """Remove todos os originais armazenados sob o prefixo `<conta_id>/` (RNF01)."""
        if not conta_id or conta_id == "anonimo":
            return 0
        removidos = 0
        objetos = list(self.cliente.list_objects(self.bucket, prefix=f"{conta_id}/", recursive=True))
        for obj in objetos:
            nome = getattr(obj, "object_name", None) or str(obj)
            self.cliente.remove_object(self.bucket, nome)
            removidos += 1
        return removidos
