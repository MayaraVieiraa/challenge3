"""Autenticação OAuth2 com Argon2, sessões que expiram e limite de tentativas (RNF01)."""
from __future__ import annotations

import hashlib
import threading
import time
from collections import defaultdict, deque
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_HASHER = PasswordHasher()


def gerar_hash_senha(senha: str) -> str:
    if len(senha) < 8:
        raise ValueError("A senha deve ter pelo menos 8 caracteres.")
    return _HASHER.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    try:
        return bool(_HASHER.verify(senha_hash, senha))
    except VerifyMismatchError:
        return False
    except Exception:
        return False


class LimitadorLogin:
    """Limita tentativas falhas de login por identificador em janela deslizante."""

    def __init__(self, max_tentativas: int = 5, janela_segundos: int = 900) -> None:
        self.max_tentativas = max_tentativas
        self.janela_segundos = janela_segundos
        self._falhas: dict[str, deque[float]] = defaultdict(deque)
        self._trava = threading.Lock()

    @staticmethod
    def _chave(identificador: str) -> str:
        return hashlib.sha256(identificador.strip().lower().encode("utf-8")).hexdigest()

    def permitir(self, identificador: str) -> bool:
        agora = time.monotonic()
        chave = self._chave(identificador)
        with self._trava:
            fila = self._falhas[chave]
            while fila and agora - fila[0] >= self.janela_segundos:
                fila.popleft()
            return len(fila) < self.max_tentativas

    def registrar_falha(self, identificador: str) -> None:
        agora = time.monotonic()
        chave = self._chave(identificador)
        with self._trava:
            self._falhas[chave].append(agora)

    def limpar(self, identificador: str) -> None:
        chave = self._chave(identificador)
        with self._trava:
            self._falhas.pop(chave, None)


def extrair_bearer(autorizacao: str | None) -> str | None:
    if not autorizacao:
        return None
    partes = autorizacao.strip().split(None, 1)
    if len(partes) == 2 and partes[0].lower() == "bearer":
        return partes[1].strip()
    return None


def dependencias_auth_disponiveis(config: Any) -> bool:
    return bool(getattr(config, "database_url", "").strip())
