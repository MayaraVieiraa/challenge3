"""API do Lexai (FastAPI): saúde, autenticação Argon2, envio com opt-in, SSE com reconexão, catálogos e LGPD.

Regra inegociável: nunca importa bibliotecas de ML (`tests/backend/test_sem_ml.py`).
"""
from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml
from fastapi import Depends, FastAPI, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from redis import Redis
from redis.asyncio import Redis as AsyncRedis

from comum.log import configurar, registrador
from worker.filas import canal_tarefa

from . import auth, banco, filas, logs
from .armazenamento import ArmazenamentoOriginais, ArquivoRecusado, extensao, guardar_entrada
from .config import config

log = registrador("backend")


@asynccontextmanager
async def ciclo(_app: FastAPI):
    configurar("backend")
    log.info("backend no ar", extra={"ambiente": config.lexai_ambiente, "minio": bool(config.minio_endpoint)})
    yield


app = FastAPI(title="Lexai", version="0.2.0", lifespan=ciclo)
if config.cors_origens:
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in config.cors_origens.split(",")],
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"])

AVISO_FIXO = (
    "O Lexai explica o que o documento diz; não substitui advogado, Defensoria Pública ou o setor de atermação."
)

_LIMITADOR_LOGIN = auth.LimitadorLogin(max_tentativas=config.max_tentativas_login)
_PASTA_CORPUS = Path(__file__).resolve().parents[1] / "corpus"


def get_redis() -> Redis:
    return Redis.from_url(config.redis_url)


def _conectar_db():
    url = config.database_url.strip().replace("postgresql+psycopg://", "postgresql://", 1)
    if not url:
        return None
    import psycopg

    return psycopg.connect(url, autocommit=True)


def _armazenamento() -> ArmazenamentoOriginais | None:
    if not config.minio_endpoint or not config.minio_access_key or not config.minio_secret_key:
        return None
    return ArmazenamentoOriginais(
        endpoint=config.minio_endpoint,
        access_key=config.minio_access_key,
        secret_key=config.minio_secret_key,
        bucket=config.minio_bucket,
        secure=config.minio_seguro,
        chave_cripto=config.minio_chave_cripto,
    )


def usuario_atual(authorization: str | None = Header(default=None)) -> str:
    token = auth.extrair_bearer(authorization)
    if not config.database_url.strip():
        return "anonimo"
    if not token:
        return "anonimo"
    with _conectar_db() as conn:
        conta_id = banco.validar_sessao(conn, token)
    if not conta_id:
        raise HTTPException(status_code=401, detail="Sessão inválida ou expirada.")
    return conta_id


class Credenciais(BaseModel):
    email: str
    senha: str


class Pergunta(BaseModel):
    pergunta: str
    documento_id: str | None = None


class TarefaCriada(BaseModel):
    tarefa_id: str
    aviso: str = AVISO_FIXO


@app.get("/health")
def health() -> dict:
    """Liveness: o processo responde (o orquestrador de contêineres reinicia se falhar)."""
    return {"status": "ok"}


@app.get("/ready")
def ready(redis: Redis = Depends(get_redis)) -> JSONResponse:
    """Readiness: Redis (fila) e Postgres respondem e há worker vivo. 503 tira o backend do balanceamento."""
    checagens: dict[str, str] = {}
    try:
        redis.ping()
        checagens["redis"] = "ok"
        from rq import Worker

        checagens["workers"] = str(len(Worker.all(connection=redis)))
    except Exception as e:  # noqa: BLE001
        checagens["redis"] = f"falha: {type(e).__name__}"
    if config.database_url:
        try:
            from sqlalchemy import create_engine, text

            with create_engine(config.database_url, pool_pre_ping=True).connect() as c:
                c.execute(text("select 1"))
            checagens["postgres"] = "ok"
        except Exception as e:  # noqa: BLE001
            checagens["postgres"] = f"falha: {type(e).__name__}"
    pronto = all(v == "ok" for k, v in checagens.items() if k != "workers")
    return JSONResponse({"status": "pronto" if pronto else "indisponivel", **checagens}, status_code=200 if pronto else 503)


@app.post("/auth/registrar")
def registrar(cred: Credenciais) -> dict:
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado para contas.")
    with _conectar_db() as conn:
        try:
            conta_id = banco.criar_conta(conn, cred.email, cred.senha)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except Exception:
            raise HTTPException(status_code=409, detail="Conta já cadastrada.") from None
        token, expira = banco.criar_sessao(conn, conta_id, minutos=config.sessao_minutos)
    logs.registrar_evento("conta_criada", conta_id=conta_id)
    return {"conta_id": conta_id, "access_token": token, "token_type": "bearer", "expira_em": expira.isoformat()}


@app.post("/auth/login")
def login(cred: Credenciais) -> dict:
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado para contas.")
    if not _LIMITADOR_LOGIN.permitir(cred.email):
        raise HTTPException(status_code=429, detail="Muitas tentativas de login. Aguarde alguns minutos.")
    with _conectar_db() as conn:
        conta_id = banco.autenticar_conta(conn, cred.email, cred.senha)
        if not conta_id:
            _LIMITADOR_LOGIN.registrar_falha(cred.email)
            raise HTTPException(status_code=401, detail="E-mail ou senha inválidos.")
        _LIMITADOR_LOGIN.limpar(cred.email)
        token, expira = banco.criar_sessao(conn, conta_id, minutos=config.sessao_minutos)
    logs.registrar_evento("login_sucesso", conta_id=conta_id)
    return {"conta_id": conta_id, "access_token": token, "token_type": "bearer", "expira_em": expira.isoformat()}


@app.post("/auth/logout")
def logout(authorization: str | None = Header(default=None)) -> dict:
    token = auth.extrair_bearer(authorization)
    if config.database_url.strip() and token:
        with _conectar_db() as conn:
            banco.revogar_sessao(conn, token)
    return {"ok": True}


@app.delete("/conta/meus-dados")
def apagar_meus_dados(usuario: str = Depends(usuario_atual)) -> dict:
    if usuario == "anonimo":
        raise HTTPException(status_code=401, detail="Autentique-se para apagar seus dados.")
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado.")
    arm = _armazenamento()
    with _conectar_db() as conn:
        resumo = banco.apagar_dados_usuario(conn, usuario, armazenamento=arm)
    logs.registrar_evento("dados_apagados", conta_id=usuario, **resumo)
    return {"ok": True, **resumo}


@app.get("/catalogo/fases")
def listar_fases() -> dict:
    arq = _PASTA_CORPUS / "catalogo_fases.yml"
    return yaml.safe_load(arq.read_text(encoding="utf-8"))


@app.get("/catalogo/checklists")
def listar_checklists() -> dict:
    arq = _PASTA_CORPUS / "checklists_provas.yml"
    return yaml.safe_load(arq.read_text(encoding="utf-8"))


@app.post("/tarefas/documentos", response_model=TarefaCriada)
async def enviar_documento(
    arquivo: UploadFile,
    guardar: bool = Form(False),
    redis: Redis = Depends(get_redis),
    usuario: str = Depends(usuario_atual),
) -> TarefaCriada:
    if guardar and usuario == "anonimo" and config.database_url.strip():
        raise HTTPException(status_code=401, detail="Para guardar o documento na conta, entre na sua conta primeiro.")
    # Tamanho e tipo pelo conteúdo; o nome que a pessoa deu ao arquivo não vai para o disco nem para o MinIO.
    # Sem opt-in a cópia de entrada é apagada pelo worker depois da análise (RNF01).
    dados = await arquivo.read(config.upload_max_mb * 2**20 + 1)
    try:
        referencia = guardar_entrada(dados)
    except ArquivoRecusado as e:
        raise HTTPException(status_code=413 if "maior" in str(e) else 415, detail=str(e)) from e
    tarefa_id = filas.enfileirar_documento(redis, usuario, referencia, guardar)

    original_chave = None
    if guardar and usuario != "anonimo":
        arm = _armazenamento()
        if arm is not None:
            original_chave = arm.guardar_dados(usuario, tarefa_id, dados, extensao(dados))

    if config.database_url.strip():
        prazo = datetime.now(UTC) + timedelta(days=config.retencao_dias) if guardar else None
        with _conectar_db() as conn:
            banco.registrar_tarefa_e_consentimento(
                conn,
                tarefa_id=tarefa_id,
                conta_id=usuario,
                fila="documentos",
                guardar=guardar,
                prazo_exclusao=prazo,
                original_chave=original_chave,
            )

    logs.registrar_evento("documento_enfileirado", tarefa_id=tarefa_id, guardar=guardar)
    return TarefaCriada(tarefa_id=tarefa_id)


@app.post("/tarefas/perguntas", response_model=TarefaCriada)
def enviar_pergunta(
    corpo: Pergunta,
    redis: Redis = Depends(get_redis),
    usuario: str = Depends(usuario_atual),
) -> TarefaCriada:
    tarefa_id = filas.enfileirar_pergunta(redis, usuario, corpo.pergunta, corpo.documento_id)
    if config.database_url.strip():
        with _conectar_db() as conn:
            banco.registrar_tarefa_e_consentimento(
                conn,
                tarefa_id=tarefa_id,
                conta_id=usuario,
                fila="perguntas",
                guardar=False,
            )
    logs.registrar_evento("pergunta_enfileirada", tarefa_id=tarefa_id)
    return TarefaCriada(tarefa_id=tarefa_id)


@app.get("/tarefas/{tarefa_id}/eventos")
async def eventos(
    tarefa_id: str,
    request: Request,
    ultimo_ordem: int = Query(default=-1, description="último `seq` recebido; reenvia do banco o que veio depois"),
    usuario: str = Depends(usuario_atual),
) -> StreamingResponse:
    """Reenvia do banco os eventos depois de `ultimo_ordem` (reconexão) e segue pelo pub/sub da tarefa.

    Inscreve no canal **antes** de ler o banco: um evento publicado entre a leitura e a inscrição chegaria por nenhum
    dos dois. O que vier pelos dois caminhos é descartado pelo `seq` (no banco, `resultados.ordem`).
    """
    if config.database_url.strip():
        with _conectar_db() as conn:
            if not banco.verificar_dono_tarefa(conn, tarefa_id, usuario):
                raise HTTPException(status_code=403, detail="Sem permissão para acompanhar esta tarefa.")

    redis = AsyncRedis.from_url(config.redis_url)
    pubsub = redis.pubsub()
    await pubsub.subscribe(canal_tarefa(tarefa_id))

    async def fluxo() -> AsyncIterator[str]:
        enviado = ultimo_ordem
        try:
            if config.database_url.strip():
                with _conectar_db() as conn:
                    pendentes = banco.ler_resultados_desde(conn, tarefa_id, ultimo_ordem=ultimo_ordem)
                for item in pendentes:
                    seq = int(item.pop("_ordem_banco"))
                    enviado = max(enviado, seq)
                    yield f"data: {json.dumps({'seq': seq, **item}, ensure_ascii=False, separators=(',', ':'))}\n\n"
                    if item.get("tipo") in ("concluido", "erro"):
                        return
            while not await request.is_disconnected():
                msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if msg is None:
                    await asyncio.sleep(0.05)
                    continue
                dado = msg["data"].decode()
                seq = json.loads(dado).get("seq", 0)
                if seq and seq <= enviado:
                    continue  # já saiu do banco
                enviado = max(enviado, seq)
                yield f"data: {dado}\n\n"
                if '"tipo":"concluido"' in dado or '"tipo":"erro"' in dado:
                    break
        finally:
            await pubsub.unsubscribe()
            await redis.aclose()

    return StreamingResponse(fluxo(), media_type="text/event-stream")
