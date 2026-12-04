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

from comum.datajud import ConsultaRecusada, Processo
from comum.log import configurar, registrador
from contratos import Erro
from worker.filas import canal_tarefa, historico_tarefa

from . import auth, banco, filas, logs, privacidade, processos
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

FALHA_SEM_EVENTO = Erro(mensagem="Não consegui terminar a tarefa.",
                        o_que_fazer="Tente de novo daqui a alguns minutos.")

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


class Cadastro(Credenciais):
    versao_termos: str = ""  # a versão que a pessoa marcou na tela


class AceiteTermos(BaseModel):
    versao_termos: str


def _exigir_versao_vigente(versao: str) -> None:
    if versao != banco.VERSAO_TERMOS:
        raise HTTPException(status_code=400, detail="Leia e aceite os termos atuais para continuar. Recarregue a página.")


def conta_com_termos(usuario: str = Depends(usuario_atual)) -> str:
    """Só passa quem tem conta e aceitou os termos vigentes (decisão 0022)."""
    if usuario == "anonimo":
        raise HTTPException(status_code=401, detail="Entre na sua conta para consultar um processo.")
    with _conectar_db() as conn:
        if not banco.termos_aceitos(conn, usuario):
            raise HTTPException(status_code=403, detail="Aceite os termos atuais para consultar um processo.")
    return usuario


class Pergunta(BaseModel):
    pergunta: str
    documento_id: str | None = None


class ConsultaProcesso(BaseModel):
    numero: str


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
def registrar(cred: Cadastro) -> dict:
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado para contas.")
    _exigir_versao_vigente(cred.versao_termos)
    with _conectar_db() as conn:
        try:
            conta_id = banco.criar_conta(conn, cred.email, cred.senha)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except banco.ContaExistente:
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
        pendentes = not banco.termos_aceitos(conn, conta_id)
    logs.registrar_evento("login_sucesso", conta_id=conta_id)
    return {"conta_id": conta_id, "access_token": token, "token_type": "bearer", "expira_em": expira.isoformat(),
            "termos_pendentes": pendentes}


@app.post("/conta/aceitar-termos")
def aceitar_termos(aceite: AceiteTermos, usuario: str = Depends(usuario_atual)) -> dict:
    if usuario == "anonimo":
        raise HTTPException(status_code=401, detail="Entre na sua conta para aceitar os termos.")
    _exigir_versao_vigente(aceite.versao_termos)
    with _conectar_db() as conn:
        banco.aceitar_termos(conn, usuario)
    logs.registrar_evento("termos_aceitos", conta_id=usuario)
    return {"ok": True}


@app.post("/auth/logout")
def logout(authorization: str | None = Header(default=None)) -> dict:
    token = auth.extrair_bearer(authorization)
    if config.database_url.strip() and token:
        with _conectar_db() as conn:
            banco.revogar_sessao(conn, token)
    return {"ok": True}


@app.delete("/conta/meus-dados")
def apagar_meus_dados(redis: Redis = Depends(get_redis), usuario: str = Depends(usuario_atual)) -> dict:
    if usuario == "anonimo":
        raise HTTPException(status_code=401, detail="Autentique-se para apagar seus dados.")
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado.")
    arm = _armazenamento()
    with _conectar_db() as conn:
        tarefas = banco.listar_tarefas(conn, usuario)
        # Redis primeiro: se falhar, a conta continua existindo e a pessoa pode pedir de novo.
        no_redis = privacidade.apagar_do_redis(redis, usuario, tarefas)
        resumo = {**banco.apagar_dados_usuario(conn, usuario, armazenamento=arm), **no_redis}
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


@app.post("/processos/consultar", response_model=Processo)
def consultar_processo(corpo: ConsultaProcesso, _conta: str = Depends(conta_com_termos)) -> Processo:
    """Metadados no DataJud, só com conta e termos aceitos (decisão 0022). POST para o número não aparecer no endereço
    nem nos logs."""
    try:
        return processos.consultar(corpo.numero, config.datajud_api_key)
    except ConsultaRecusada as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from e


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
    # A guarda é conferida antes de enfileirar: nunca registrar consentimento para um original que não será guardado.
    armazenamento = _armazenamento() if guardar and usuario != "anonimo" else None
    if guardar and usuario != "anonimo" and armazenamento is None:
        Path(referencia).unlink(missing_ok=True)
        raise HTTPException(status_code=503, detail="A guarda de documentos está desligada neste servidor. "
                            "Envie sem marcar a opção de guardar.")
    tarefa_id = filas.enfileirar_documento(redis, usuario, referencia, guardar)
    privacidade.registrar_dono(redis, tarefa_id, usuario, config.sessao_minutos * 60)

    original_chave = None
    if armazenamento is not None:
        original_chave = armazenamento.guardar_dados(usuario, tarefa_id, dados, extensao(dados))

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
    privacidade.registrar_dono(redis, tarefa_id, usuario, config.sessao_minutos * 60)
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
    ultimo_ordem: int = Query(default=0, description="último `seq` recebido; reenvia o que veio depois"),
    usuario: str = Depends(usuario_atual),
) -> StreamingResponse:
    """Envia por SSE o que já foi publicado (histórico no Redis ou, se expirou, o banco) e segue pelo pub/sub.

    Na reconexão o cliente manda `ultimo_ordem` (ou `Last-Event-ID`) e recebe só o que faltou. Só o dono lê a tarefa
    de uma conta, com ou sem banco.
    """
    redis = AsyncRedis.from_url(config.redis_url)
    if not privacidade.pode_ler(await redis.get(privacidade.chave_dono(tarefa_id)), usuario):
        await redis.aclose()
        raise HTTPException(status_code=403, detail="Sem permissão para acompanhar esta tarefa.")
    if config.database_url.strip():
        with _conectar_db() as conn:
            if not banco.verificar_dono_tarefa(conn, tarefa_id, usuario):
                await redis.aclose()
                raise HTTPException(status_code=403, detail="Sem permissão para acompanhar esta tarefa.")
    cabecalho = request.headers.get("last-event-id", "")
    visto = max(ultimo_ordem, int(cabecalho) if cabecalho.isdecimal() else 0)

    async def fluxo() -> AsyncIterator[str]:
        nonlocal visto
        pubsub = redis.pubsub()
        # Assina antes de ler o histórico: nada se perde no intervalo, e o `seq` descarta o que vier repetido.
        await pubsub.subscribe(canal_tarefa(tarefa_id))
        try:
            pendentes = await redis.lrange(historico_tarefa(tarefa_id), 0, -1)
            if not pendentes and config.database_url.strip():
                with _conectar_db() as conn:
                    for item in banco.ler_resultados_desde(conn, tarefa_id, ultimo_ordem=visto):
                        seq = int(item.pop("_ordem_banco"))
                        pendentes.append(json.dumps({"seq": seq, **item}, ensure_ascii=False,
                                                    separators=(",", ":")).encode())
            while not await request.is_disconnected():
                if pendentes:
                    bruto = pendentes.pop(0)
                else:
                    msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                    if msg is None:
                        # Tarefa que morreu sem publicar o fim (processo abortado, tempo esgotado) não pode deixar a
                        # tela esperando. Relê o histórico antes, para não atropelar um evento que acabou de sair.
                        if await redis.hget(f"rq:job:{tarefa_id}", "status") == b"failed":
                            pendentes = [m for m in await redis.lrange(historico_tarefa(tarefa_id), 0, -1)
                                         if json.loads(m).get("seq", 0) > visto]
                            if not pendentes:
                                yield f"data: {FALHA_SEM_EVENTO.model_dump_json()}\n\n"
                                break
                        await asyncio.sleep(0.05)
                        continue
                    bruto = msg["data"]
                dado = bruto.decode()
                seq = json.loads(dado).get("seq", 0)
                fim = '"tipo":"concluido"' in dado or '"tipo":"erro"' in dado
                if seq and seq <= visto:
                    if fim:
                        break
                    continue
                visto = max(visto, seq)
                yield (f"id: {seq}\n" if seq else "") + f"data: {dado}\n\n"
                if fim:
                    break
        finally:
            await pubsub.unsubscribe()
            await redis.aclose()

    return StreamingResponse(fluxo(), media_type="text/event-stream")
