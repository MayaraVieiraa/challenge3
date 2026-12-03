"""Os três pipelines do worker, um por fila.

Conecta leitura/segmentação (`worker/leitura`), classificadores (`worker/modelos`), evidência v3.6 e verificador NLI
(`worker/evidencia`) com publicação idempotente em `resultados` + pub/sub Redis.
"""
from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from contratos import Aviso, Concluido, Erro, Frase, Status, TrechoEvidencia, Versoes

from .publicacao import Gravador, _sem_banco, gravador_postgres, publicar

if TYPE_CHECKING:
    from redis import Redis


def _redis() -> Redis:
    from redis import Redis

    return Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:16379/0"))


def _gravador_padrao() -> Gravador:
    db_url = os.getenv("DATABASE_URL", "").strip().replace("postgresql+psycopg://", "postgresql://", 1)
    return gravador_postgres(db_url) if db_url else _sem_banco


_SERVICO_CACHE: Any | None = None
_VERIFICADOR_CACHE: Any | None = None


def _verificador_padrao() -> Any:
    global _VERIFICADOR_CACHE
    if _VERIFICADOR_CACHE is None:
        from worker.evidencia.verificador import VerificadorNLI

        _VERIFICADOR_CACHE = VerificadorNLI()
    return _VERIFICADOR_CACHE


def _servico_padrao() -> Any | None:
    """Instancia `Servico` da v3.6 se `DATABASE_URL` (e LLM) estiverem configurados; senão retorna None."""
    global _SERVICO_CACHE
    if _SERVICO_CACHE is not None:
        return _SERVICO_CACHE
    db_url = os.getenv("DATABASE_URL", "").strip().replace("postgresql+psycopg://", "postgresql://", 1)
    if not db_url:
        return None
    from worker.evidencia.busca_ferramenta import ExecutorFerramentas
    from worker.evidencia.clientes_llm import ClienteOllama, ClienteOpenAI
    from worker.evidencia.complementar import BuscaComplementar
    from worker.evidencia.recuperador import Configuracao, Recuperador
    from worker.evidencia.servico import Servico, montar_pedido_ferramentas, montar_pedido_servico

    tipo_llm = os.getenv("LEXIA_LLM", "ollama")
    modelo = os.getenv("LEXIA_MODELO") or os.getenv("LLM_MODELO", "qwen3:8b-q8_0")
    url = os.getenv("LEXIA_LLM_URL") or os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
    if tipo_llm == "openai":
        chave = os.getenv("LEXIA_LLM_CHAVE", "")
        if not chave:
            return None
        principal = ClienteOpenAI(modelo, url, chave)
    else:
        principal = ClienteOllama(modelo, url)

    rec = Recuperador(db_url, device="cpu", carregar_reranker=True)
    cfg = Configuracao()
    usar_ferramentas = os.getenv("LEXIA_FERRAMENTAS", "1") != "0"
    montar = montar_pedido_ferramentas if usar_ferramentas else montar_pedido_servico
    _SERVICO_CACHE = Servico(
        principal,
        lambda q, hoje: montar(q, rec, cfg, hoje),
        busca_complementar=BuscaComplementar(rec),
        executor=ExecutorFerramentas(rec, cfg) if usar_ferramentas else None,
    )
    return _SERVICO_CACHE


def processar_documento(
    tarefa_id: str,
    usuario_id: str,
    caminho: str,
    guardar: bool,
    *,
    redis: Any = None,
    gravar: Gravador | None = None,
    servico: Any = None,
    verificador: Any = None,
    classificador: Any = None,
    indexar_usuario: Any = None,
) -> None:
    r = redis or _redis()
    grav = gravar or _gravador_padrao()

    def emitir(ev: Any) -> None:
        publicar(r, tarefa_id, ev, gravar=grav)

    try:
        emitir(Status(etapa="lendo"))
        from worker.leitura.leitor import ler_documento

        doc = ler_documento(tarefa_id, caminho)
        if doc.qualidade_leitura < 0.4:
            emitir(
                Aviso(
                    categoria="nova_foto",
                    texto=doc.motivo_baixa_qualidade
                    or "Não foi possível ler o documento com nitidez suficiente. Envie outra foto ou o PDF original.",
                )
            )
            emitir(Concluido(versoes=Versoes()))
            return

        emitir(Status(etapa="classificando"))
        from worker.leitura.segmentador import segmentar

        segmentos = segmentar(doc)
        cls = classificador(segmentos) if classificador is not None else None

        if indexar_usuario is not None and usuario_id and usuario_id != "anonimo":
            expira = None if guardar else datetime.now(UTC) + timedelta(hours=2)
            indexar_usuario(usuario_id, tarefa_id, segmentos, expira)

        srv = servico if servico is not None else _servico_padrao()
        if srv is not None:
            from worker.evidencia.pipeline import executar_pergunta_streaming

            dispositivos = [t for t in segmentos.trechos if t.parte == "dispositivo"]
            ordenados = dispositivos + [t for t in segmentos.trechos if t.parte != "dispositivo"]
            trechos_doc = [
                TrechoEvidencia(
                    id=t.id,
                    indice="trechos_usuario",
                    tipo_fonte="documento_usuario",
                    texto=t.texto,
                    fonte="Documento enviado",
                    versao="atual",
                    nota_reranker=1.0,
                )
                for t in ordenados[:8]
            ]
            contexto_doc = "\n".join([t.texto for t in dispositivos[:3]] or [t.texto for t in segmentos.trechos[:3]])
            tipo_info = f"Tipo: {cls.tipo_documento}; Fase: {cls.fase}. " if cls else ""
            consulta = (
                f"Explique em linguagem simples o que este documento trabalhista decide: "
                f"{tipo_info}{contexto_doc[:1200]}"
            )
            verif = verificador if verificador is not None else _verificador_padrao()
            executar_pergunta_streaming(
                tarefa_id,
                consulta,
                servico=srv,
                verificador=verif,
                publicar_evento=emitir,
                trechos_extras=trechos_doc,
            )
            return

        # Sem serviço LLM configurado: entrega os trechos literais do dispositivo com aviso de fallback seguro.
        trechos_entrega = [t for t in segmentos.trechos if t.parte == "dispositivo"] or segmentos.trechos[:3]
        for idx, trecho in enumerate(trechos_entrega):
            emitir(
                Frase(
                    ordem=idx,
                    texto=f"Trecho literal ({trecho.parte}): {trecho.texto}",
                    trecho_id=trecho.id,
                    trecho_texto=trecho.texto,
                    fonte="Documento enviado",
                )
            )
        emitir(
            Aviso(
                categoria="incerteza",
                texto="Exibindo apenas trechos literais extraídos do documento (serviço de explicação indisponível).",
            )
        )
        emitir(Concluido(versoes=Versoes()))
    except Exception:
        emitir(
            Erro(
                mensagem="Não foi possível concluir a análise do documento.",
                o_que_fazer="Verifique se o PDF ou imagem está legível e tente novamente.",
            )
        )
    finally:
        if not guardar and caminho and os.path.exists(caminho):
            os.remove(caminho)  # sem opt-in, o original é descartado (RNF01)


def responder_pergunta(
    tarefa_id: str,
    usuario_id: str,
    pergunta: str,
    documento_id: str | None,
    *,
    redis: Any = None,
    gravar: Gravador | None = None,
    servico: Any = None,
    verificador: Any = None,
) -> None:
    r = redis or _redis()
    grav = gravar or _gravador_padrao()

    def emitir(ev: Any) -> None:
        publicar(r, tarefa_id, ev, gravar=grav)

    try:
        emitir(Status(etapa="buscando"))
        srv = servico if servico is not None else _servico_padrao()
        if srv is None:
            emitir(
                Aviso(
                    categoria="incerteza",
                    texto="Serviço de perguntas ainda sem banco/modelo configurado neste worker.",
                )
            )
            emitir(Concluido(versoes=Versoes()))
            return
        verif = verificador if verificador is not None else _verificador_padrao()
        from worker.evidencia.pipeline import executar_pergunta_streaming

        executar_pergunta_streaming(tarefa_id, pergunta, servico=srv, verificador=verif, publicar_evento=emitir)
    except Exception:
        emitir(
            Erro(
                mensagem="Não foi possível processar sua pergunta agora.",
                o_que_fazer="Tente novamente em instantes ou reformule a dúvida sem dados pessoais.",
            )
        )


def ingerir_lote(
    tarefa_id: str,
    lote: str,
    *,
    database_url: str | None = None,
    promover: bool = False,
) -> dict[str, int]:
    """Divisão estrutural -> embeddings -> versão candidata -> regressão -> (Curadoria aprova) publicação."""
    db_url = (
        (database_url or os.getenv("DATABASE_URL", ""))
        .strip()
        .replace("postgresql+psycopg://", "postgresql://", 1)
    )
    if not db_url:
        raise ValueError("DATABASE_URL obrigatória para ingerir lote em corpus_juridico.")
    if not lote or not lote.strip():
        raise ValueError("Identificador de lote/versão obrigatório para ingestão jurídica.")

    import psycopg
    from pgvector.psycopg import register_vector

    from worker.ingestao.scripts.migrar_para_corpus_juridico import migrar_para_corpus_juridico

    with psycopg.connect(db_url, autocommit=False) as conn:
        register_vector(conn)
        contagens = migrar_para_corpus_juridico(conn, versao=lote, promover=promover)
        conn.commit()
    return contagens
