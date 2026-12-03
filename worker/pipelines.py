"""Os três pipelines do worker, um por fila.

Cada etapa abaixo tem dono e issue própria; os módulos conversam pelos contratos em contratos/.
"""
import os

from redis import Redis

from comum.log import registrador
from contratos import Aviso, Concluido, Erro, Status, Versoes

from .filas import PERGUNTAS
from .publicacao import publicar

log = registrador("worker.pipelines")

LIMIAR_QUALIDADE_LEITURA = 0.5


def _redis() -> Redis:
    return Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:16379/0"))


def ultima_tentativa() -> bool:
    """True se o RQ não vai refazer a tarefa atual depois de uma falha (ou se não há job do RQ: testes, CLI)."""
    try:
        from rq import get_current_job

        job = get_current_job()
    except Exception:  # noqa: BLE001
        return True
    return job is None or not getattr(job, "retries_left", None)


def processar_documento(tarefa_id: str, usuario_id: str, caminho: str, guardar: bool, redis: Redis | None = None,
                        orquestrador=None) -> None:
    """PDF → leitura → segmentos → tipo/fase, campos e resultado → frases sobre o documento (com o trecho literal) →
    explicação da lei dos pedidos pelo sistema multiagente → concluído. Cada evento é publicado assim que sai."""
    from .documento import analisar, pergunta_sobre_pedidos
    from .leitura.leitor import ler_documento
    from .modelos.registro import em_uso, versoes

    r = redis or _redis()

    def pub(evento):
        publicar(r, tarefa_id, evento)

    def guardar_trechos(doc, analise):
        """Trechos mascarados do documento para as perguntas sobre ele (#89); somem com a sessão sem opt-in."""
        from . import trechos_usuario
        documento = documento_analisado(doc, analise)
        trechos_usuario.gravar(r, usuario_id, tarefa_id, documento)

    from .armazenamento import arquivo_local

    ultima = ultima_tentativa()

    def entrada(ref, guardar_original):
        return arquivo_local(ref, guardar_original, ultima_tentativa=ultima)

    try:
        _processar(tarefa_id, caminho, guardar, orquestrador, pub, entrada, ler_documento, analisar,
                   pergunta_sobre_pedidos, em_uso, versoes, guardar_trechos)
    except Exception:
        log.exception("falha no documento", extra={"tarefa": tarefa_id, "ultima_tentativa": ultima})
        if ultima:  # antes disso o RQ tenta de novo: um Erro agora fecharia o acompanhamento no app
            pub(Erro(mensagem="Não consegui terminar a análise do documento.",
                     o_que_fazer="Tente enviar de novo daqui a alguns minutos."))
        raise  # o RQ refaz uma vez (MAX_TENTATIVAS)


def documento_analisado(doc, analise):
    """DocumentoLido + Analise -> o contrato que os agentes recebem sobre o arquivo (trechos já mascarados)."""
    from contratos.agentes import DocumentoAnalisado

    from .leitura.extracao import artigos_citados, trechos_para_evidencia

    texto = "\n".join(t.texto for t in analise.segmentos.trechos)
    return DocumentoAnalisado(
        modalidade=getattr(doc, "modalidade", "pdf"), origem=doc.origem, paginas=len(doc.paginas),
        qualidade_leitura=doc.qualidade_leitura, legivel=True, classificacao=analise.classificacao,
        artigos_citados=artigos_citados(texto), trechos=trechos_para_evidencia(analise.segmentos, "documento"))


def _processar(tarefa_id, caminho, guardar, orquestrador, pub, arquivo_local, ler_documento, analisar,
               pergunta_sobre_pedidos, em_uso, versoes, guardar_trechos=None) -> None:
    with arquivo_local(caminho, guardar) as local:
        pub(Status(etapa="lendo"))
        doc = ler_documento(tarefa_id, local)
        if doc.qualidade_leitura < LIMIAR_QUALIDADE_LEITURA:
            pub(Aviso(categoria="nova_foto", texto="Não consegui ler bem o documento"
                      + (f" ({doc.motivo_baixa_qualidade})" if doc.motivo_baixa_qualidade else "")
                      + ". Envie de novo, com boa luz, sem cortes e com a página inteira."))
            pub(Concluido(versoes=Versoes()))
            return
        pub(Status(etapa="classificando"))
        modelos = em_uso()
        analise = analisar(doc, modelos)
        from .modelos.monitoramento import registrar_analise

        registrar_analise(tarefa_id, doc, analise, modelos)
        if guardar_trechos is not None:
            try:
                guardar_trechos(doc, analise)
            except Exception:  # sem os trechos, o resumo sai igual; só a pergunta sobre o documento fica geral
                log.warning("trechos do documento não guardados", extra={"tarefa": tarefa_id})
        if analise.classificacao.abstencao:
            pub(Aviso(categoria="incerteza", texto="Não tenho certeza do tipo deste documento; confira no cabeçalho."))
        for frase in analise.frases:
            pub(frase)
        from .evidencia import catalogo

        do_catalogo = catalogo.frases(analise.classificacao, inicio=len(analise.frases))
        for frase in do_catalogo:  # RF05 e RF08: próximos passos e provas, com o artigo literal ao lado
            pub(frase)
        if do_catalogo:
            pub(Aviso(categoria="encaminhamento",
                      texto=catalogo.AVISO_APROVADO if catalogo.aprovado() else catalogo.AVISO_REVISAO))
        indices = {"catalogo": catalogo.versao()} if do_catalogo else {}
        pergunta = pergunta_sobre_pedidos(analise)
        sem_llm = os.getenv("LEXAI_SEM_LLM") == "1"  # documento sem a explicação da LLM (teste de integração, LLM fora)
        orq = orquestrador if orquestrador is not None else (_orquestrador() if pergunta and not sem_llm else None)
        if pergunta and orq is not None:
            base, dos_modelos = len(analise.frases) + len(do_catalogo), versoes(modelos)

            def repassar(e):
                if e.tipo == "frase":  # a numeração continua depois das frases sobre o documento
                    e = e.model_copy(update={"ordem": e.ordem + base})
                elif e.tipo == "concluido":
                    e = e.model_copy(update={"versoes": e.versoes.model_copy(
                        update={"modelos": {**dos_modelos, **e.versoes.modelos},
                                "indices": {**indices, **e.versoes.indices}})})
                pub(e)

            orq.publicar = repassar
            orq.responder(pergunta, tarefa_id=tarefa_id)  # publica as frases verificadas e o próprio Concluido
        else:
            pub(Concluido(versoes=Versoes(modelos=versoes(modelos), indices=indices)))


_ORQUESTRADOR = None


def _orquestrador():
    """Montado uma vez por processo: só o worker carrega modelos (manual)."""
    global _ORQUESTRADOR
    if _ORQUESTRADOR is None:
        from .evidencia.agentes.montagem import montar

        _ORQUESTRADOR = montar(os.getenv("BUSCADOR", "local"))
    return _ORQUESTRADOR


def responder_pergunta(tarefa_id: str, usuario_id: str, pergunta: str, documento_id: str | None,
                       redis: Redis | None = None, orquestrador=None) -> None:
    """Sistema multiagente: Triagem → Pesquisa → Análise → Comunicação → Validação (worker/evidencia/agentes).

    Com `documento_id`, a Pesquisa busca também nos trechos do documento **deste** usuário (#89)."""
    from . import trechos_usuario

    r = redis or _redis()
    orq = orquestrador if orquestrador is not None else _orquestrador()

    def pub(evento):
        publicar(r, tarefa_id, evento, fila=PERGUNTAS)

    documento = trechos_usuario.ler(r, usuario_id, documento_id) if documento_id else None
    if documento_id and documento is None:
        pub(Aviso(categoria="incerteza", texto="Não encontrei mais o documento que você enviou (a sessão pode ter "
                  "expirado). Respondo com a lei e a jurisprudência; envie o documento de novo para perguntar sobre ele."))
    orq.publicar = pub
    try:
        estado = orq.responder(pergunta, tarefa_id=tarefa_id, documento=documento)
    except Exception:
        ultima = ultima_tentativa()
        log.exception("falha na pergunta", extra={"tarefa": tarefa_id, "ultima_tentativa": ultima})
        if ultima:  # sem este evento o app ficaria esperando a resposta para sempre
            pub(Erro(mensagem="Não consegui responder a sua pergunta agora.",
                     o_que_fazer="Tente de novo daqui a alguns minutos."))
        raise
    from .modelos.monitoramento import registrar_validacao
    from .modelos.registro import em_uso

    registrar_validacao(tarefa_id, estado, em_uso()["verificador_nli"].rotulo)


def ingerir_lote(tarefa_id: str, lote: str = "recorte-demo", redis: Redis | None = None, ingerir=None) -> None:
    """Fila ingestao_juridica: lote → versão candidata em corpus_juridico → regressão. Para na candidata: a promoção
    a em_uso é da Curadoria (`python -m worker.ingestao.corpus_juridico promover <versao> --aprovado-por ...`)."""
    from .filas import INGESTAO_JURIDICA

    r = redis or _redis()

    def pub(evento):
        publicar(r, tarefa_id, evento, fila=INGESTAO_JURIDICA)

    if ingerir is None:
        from .ingestao.corpus_juridico import ingerir
    from .ingestao.corpus_juridico import resumo

    try:
        reg = ingerir(lote, device=os.getenv("DISPOSITIVO") or None, ao_avancar=lambda etapa: pub(Status(etapa=etapa)))
    except Exception as e:
        log.exception("ingestão jurídica falhou", extra={"tarefa": tarefa_id, "lote": lote})
        pub(Erro(mensagem=f"A ingestão do lote {lote} falhou ({type(e).__name__}).",
                 o_que_fazer="Veja o log do worker; a versão em uso não mudou."))
        raise
    log.info("ingestão jurídica", extra={"tarefa": tarefa_id, "resumo": resumo(reg)})
    pub(Aviso(categoria="incerteza" if not reg.aprovada else "encaminhamento",
              texto=f"{resumo(reg)}. A versão fica como candidata até a Curadoria aprovar."))
    pub(Concluido(versoes=Versoes(indices={"corpus_juridico": f"{reg.versao};candidata;"
                                                              f"regressao={'ok' if reg.aprovada else 'reprovada'}"})))
