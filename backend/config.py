import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    redis_url: str = os.getenv("REDIS_URL", "redis://127.0.0.1:16379/0")
    database_url: str = os.getenv("DATABASE_URL", "")
    sessao_minutos: int = int(os.getenv("SESSAO_MINUTOS", "60"))
    max_tentativas_login: int = int(os.getenv("MAX_TENTATIVAS_LOGIN", "5"))
    retencao_dias: int = int(os.getenv("RETENCAO_DIAS") or os.getenv("PRAZO_GUARDA_DIAS", "30"))
    minio_endpoint: str = os.getenv("MINIO_ENDPOINT", "")
    minio_access_key: str = os.getenv("MINIO_ACCESS_KEY") or os.getenv("MINIO_ROOT_USER", "")
    minio_secret_key: str = os.getenv("MINIO_SECRET_KEY") or os.getenv("MINIO_ROOT_PASSWORD", "")
    minio_bucket: str = os.getenv("MINIO_BUCKET") or os.getenv("MINIO_BUCKET_ORIGINAIS", "originais")
    minio_seguro: bool = os.getenv("MINIO_SEGURO", "false").lower() == "true"
    minio_chave_cripto: str = os.getenv("MINIO_CHAVE_CRIPTO") or os.getenv("SEGREDO_SESSAO", "")


config = Config()
