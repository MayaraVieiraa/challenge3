"""Configuração do backend (pydantic-settings): lê o ambiente/.env e valida na partida.

Em produção (`LEXAI_AMBIENTE=producao`) a partida falha se um segredo ficou com o valor de exemplo do `.env.example`.
"""
from __future__ import annotations

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

VALORES_DE_EXEMPLO = {"troque-esta-senha", "troque-esta-senha-minio", "troque-este-segredo", ""}


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    lexai_ambiente: str = "desenvolvimento"
    redis_url: str = "redis://127.0.0.1:16379/0"
    database_url: str = ""
    sessao_minutos: int = 60
    segredo_sessao: str = "troque-este-segredo"
    max_tentativas_login: int = 5
    # prazo de exclusão do original guardado com opt-in (RETENCAO_DIAS ou, no .env.example, PRAZO_GUARDA_DIAS)
    retencao_dias: int = Field(30, validation_alias=AliasChoices("retencao_dias", "prazo_guarda_dias"))
    # Entrada do documento: com MinIO o arquivo vai para o bucket de entrada e a fila leva a chave do objeto (backend e
    # worker podem estar em máquinas diferentes); sem MinIO, pasta temporária compartilhada (desenvolvimento).
    minio_endpoint: str = ""
    minio_root_user: str = ""
    minio_root_password: str = ""
    minio_seguro: bool = False
    minio_bucket_entrada: str = "entrada"
    # guarda do original com opt-in (#33): bucket próprio, conteúdo cifrado
    minio_bucket: str = Field("originais", validation_alias=AliasChoices("minio_bucket", "minio_bucket_originais"))
    minio_chave_cripto: str = ""
    upload_max_mb: int = 20
    datajud_api_key: str = ""  # chave pública do DataJud; sem ela a consulta de processo responde 503
    cors_origens: str = ""  # vírgula; vazio = mesma origem (o Caddy serve app e API no mesmo domínio)

    @property
    def producao(self) -> bool:
        return self.lexai_ambiente == "producao"

    @property
    def minio_access_key(self) -> str:
        return self.minio_root_user

    @property
    def minio_secret_key(self) -> str:
        return self.minio_root_password

    @model_validator(mode="after")
    def _segredos_de_producao(self):
        if not self.minio_chave_cripto:
            self.minio_chave_cripto = self.segredo_sessao
        if self.producao:
            fracos = [n for n in ("segredo_sessao", "minio_root_password") if getattr(self, n) in VALORES_DE_EXEMPLO]
            if fracos or "troque-esta-senha" in self.database_url:
                raise ValueError(f"segredos com valor de exemplo em produção: {fracos or ['database_url']}")
        return self


config = Config()
