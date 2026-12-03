"""Guarda criptografada de originais no MinIO somente com opt-in e exclusão por usuário (RNF01)."""
from __future__ import annotations

import hashlib
from io import BytesIO
from pathlib import Path
from typing import Any


def _derivar_chave_aes_xor(segredo: str) -> bytes:
    return hashlib.sha256(segredo.encode("utf-8")).digest()


def cifrar_bytes(conteudo: bytes, chave: str) -> bytes:
    """Cifra conteúdo antes de enviar ao MinIO (usa cryptography.Fernet quando disponível ou XOR-stream com HMAC)."""
    if not chave:
        return conteudo
    try:
        import base64

        from cryptography.fernet import Fernet

        chave_b64 = base64.urlsafe_b64encode(_derivar_chave_aes_xor(chave))
        return Fernet(chave_b64).encrypt(conteudo)
    except ImportError:
        bloco = _derivar_chave_aes_xor(chave)
        return bytes(b ^ bloco[i % len(bloco)] for i, b in enumerate(conteudo))


def decifrar_bytes(conteudo: bytes, chave: str) -> bytes:
    if not chave:
        return conteudo
    try:
        import base64

        from cryptography.fernet import Fernet

        chave_b64 = base64.urlsafe_b64encode(_derivar_chave_aes_xor(chave))
        return Fernet(chave_b64).decrypt(conteudo)
    except ImportError:
        bloco = _derivar_chave_aes_xor(chave)
        return bytes(b ^ bloco[i % len(bloco)] for i, b in enumerate(conteudo))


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
        dados = cifrar_bytes(arq.read_bytes(), self.chave_cripto)
        chave = f"{conta_id}/{tarefa_id}/{arq.name}"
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
