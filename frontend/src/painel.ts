/** Deriva o que as telas mostram a partir do que existe de verdade: o processo consultado e o documento analisado. */
import type { Processo } from "./api";
import { semAcento, temFrases } from "./estado";
import type { DocumentoEnviado } from "./estado";
import type { Evento } from "./eventos";

export type Frase = Extract<Evento, { tipo: "frase" }>;
export type Etapa = { nome: string; detalhe: string; estado: "done" | "current" | "next" };

export function dataBr(valor: string | null | undefined) {
  const m = /^(\d{4})-?(\d{2})-?(\d{2})/.exec(valor ?? "");
  return m ? `${m[3]}/${m[2]}/${m[1]}` : valor || "sem data";
}

export const principal = (documentos: DocumentoEnviado[]) => documentos.find(temFrases) ?? documentos[0] ?? null;

const doDocumento = (f: Frase) => f.fonte.toLowerCase().startsWith("seu documento");

export function leitura(documento: DocumentoEnviado | null) {
  const eventos = documento?.eventos ?? [];
  const corte = eventos.findIndex((e) => e.tipo === "status" && e.etapa === "buscando");
  const frases = eventos.flatMap((e, i) => (e.tipo === "frase" ? [{ f: e, i }] : []));
  const resumo = frases.filter(({ f }) => doDocumento(f)).map(({ f }) => f);
  const pedidos = resumo.flatMap((f) => {
    const m = /^Sobre (.+?), o (?:direito|pedido) (.+?) nesta (?:decisão|sentença)\.$/.exec(f.texto);
    return m ? [{ nome: m[1][0].toUpperCase() + m[1].slice(1), resultado: m[2], frase: f }] : [];
  });
  // Antes da etapa "buscando" vêm as frases do catálogo (próximos passos e provas); depois, a explicação da lei.
  const juridicas = frases.filter(({ f }) => !doDocumento(f));
  const proximos = juridicas.filter(({ i }) => corte < 0 || i < corte).map(({ f }) => f);
  const fundamentos = juridicas.filter(({ i }) => corte >= 0 && i > corte).map(({ f }) => f);
  return { resumo, pedidos, proximos, fundamentos };
}

/** Linha do tempo só com o que foi encontrado. Etapa sem indício fica "Sem registro": nenhuma data é inventada. */
export function etapas(processo: Processo | null, documento: DocumentoEnviado | null): Etapa[] {
  const movimentos = (processo?.instancias ?? []).flatMap((i) => i.movimentos);
  const achar = (padrao: RegExp) => movimentos.find((m) => padrao.test(semAcento(m.nome)));
  const tipo = semAcento(leitura(documento).resumo[0]?.texto ?? "");
  const acordao = tipo.includes("acordao");
  const sentenca = tipo.includes("sentenca de primeiro grau");
  const ajuizamento = processo?.instancias.map((i) => i.ajuizamento).filter(Boolean).sort()[0];
  // Com a explicação do backend, vale a classificação do catálogo (comum/explicacao_processual.py), que reconhece
  // "Provimento em Parte", agravos, embargos, extinção etc. Sem ela, os padrões abaixo são a reserva.
  const explicados = processo?.explicacao ? [...processo.explicacao.linha_do_tempo, processo.explicacao.ultima] : [];
  const ultimaDe = (...categorias: string[]) =>
    explicados.filter((m) => categorias.some((c) => (m.categoria ?? "").startsWith(c))).at(-1)?.data_exibicao ?? null;
  const porPadrao = (padrao: RegExp) => { const m = achar(padrao); return m ? dataBr(m.data) : null };
  const usaCatalogo = explicados.length > 0;
  const dataAudiencia = usaCatalogo ? ultimaDe("audiencia") : porPadrao(/audiencia/);
  const dataDecisao = usaCatalogo ? ultimaDe("sentenca", "acordo") : porPadrao(/procedencia|improcedencia|sentenca|acordao|extincao/);
  const dataRecurso = usaCatalogo ? ultimaDe("recurso", "acordao", "embargos_julgados", "transito_em_julgado")
    : porPadrao(/recurso|agravo|provimento|transito em julgado/);
  // Cobrança do que foi decidido: pela classe ("Cumprimento de sentença", "Execução…") ou por andamento de execução.
  const classeExecucao = (processo?.instancias ?? []).some((i) => /cumprimento de sentenca|execucao/.test(semAcento(i.classe ?? "")));
  const dataExecucao = usaCatalogo ? ultimaDe("execucao", "alvara", "pagamento")
    : porPadrao(/execucao|liquidacao|penhora|alvara/);
  const emExecucao = classeExecucao || dataExecucao !== null;
  // Sem andamento de liquidação/penhora, a execução começa quando o cumprimento de sentença foi ajuizado.
  const inicioCumprimento = (processo?.instancias ?? []).filter((i) => /cumprimento de sentenca|execucao/.test(semAcento(i.classe ?? "")))
    .map((i) => i.ajuizamento).filter(Boolean).sort()[0];
  const desdeExecucao = dataExecucao ?? (inicioCumprimento ? dataBr(inicioCumprimento) : null);
  // Cumprimento de sentença costuma ser um processo à parte: audiência, sentença e recurso ficam no processo principal,
  // que esta consulta não traz. "Sem registro" ali daria a entender que não aconteceram.
  const principalFora = "No processo principal";
  const achados: [string, string | null, boolean][] = [
    ["Ajuizamento", ajuizamento ? dataBr(ajuizamento) : acordao || sentenca ? "Anterior à decisão" : null, true],
    ["Audiência", dataAudiencia ?? (classeExecucao ? principalFora : null), dataAudiencia !== null],
    ["Decisão", dataDecisao ?? (acordao || sentenca ? "No documento enviado" : dataRecurso ? "Antes do recurso"
      : classeExecucao ? principalFora : emExecucao ? "Antes da execução" : null), true],
    ["Recurso", dataRecurso ?? (acordao ? "Acórdão no documento" : classeExecucao ? principalFora : null), dataRecurso !== null || acordao],
  ];
  if (emExecucao) achados.push(["Execução", desdeExecucao ? `Desde ${desdeExecucao}` : "Cobrança em andamento", true]);
  // Etapa atual: a de data mais recente (um recurso na execução, como o agravo de petição, pode vir depois do início
  // da cobrança). O que veio do documento enviado conta como mais recente; o resto sem data só desempata pela ordem.
  const DO_DOCUMENTO = new Set(["No documento enviado", "Acórdão no documento"]);
  const chave = (detalhe: string) => {
    const d = /(\d{2})\/(\d{2})\/(\d{4})/.exec(detalhe);
    if (d) return Number(`${d[3]}${d[2]}${d[1]}`);
    return DO_DOCUMENTO.has(detalhe) ? Number.POSITIVE_INFINITY : Number.NEGATIVE_INFINITY;
  };
  const atual = achados.reduce((melhor, [, d, conhecido], i) =>
    d && conhecido && (melhor < 0 || chave(d) >= chave(achados[melhor][1] as string)) ? i : melhor, -1);
  return achados.map(([nome, detalhe, conhecido], i) => ({
    nome,
    detalhe: detalhe ?? "Sem registro",
    estado: i === atual ? "current" : detalhe && conhecido ? "done" : "next",
  }));
}

/**
 * Fase do catálogo (corpus/catalogo_fases.yml) compatível com o que o DataJud mostrou. Usa só os andamentos e a
 * linha do tempo; não lê o texto de decisão nenhuma. Execução vence as demais: é a etapa mais adiante.
 */
export function faseDoCatalogo(processo: Processo | null, etapaAtual: Etapa | undefined): string | null {
  const movimentos = (processo?.instancias ?? []).flatMap((i) => i.movimentos);
  if (movimentos.some((m) => /execucao|liquidacao|penhora|transito em julgado|alvara/.test(semAcento(m.nome)))) return "execucao";
  const porEtapa: Record<string, string> = {
    Ajuizamento: "peticao_inicial",
    Audiência: "audiencia",
    Decisão: "sentenca",
    Recurso: "recurso",
  };
  if (etapaAtual?.nome === "Execução") return "execucao";
  return processo && etapaAtual ? porEtapa[etapaAtual.nome] ?? null : null;
}

/** O que o worker disse sobre um documento que não virou explicação (foto ruim, captura de tela, falha). */
export function avisosDoDocumento(documento: DocumentoEnviado | null): string[] {
  if (!documento || temFrases(documento)) return [];
  const textos = documento.eventos.flatMap((e) => {
    if (e.tipo === "erro") return [`${e.mensagem} ${e.o_que_fazer}`.trim()];
    if (e.tipo === "aviso") return [e.texto];
    return [];
  });
  return [...new Set(textos)];
}

export const DATAJUD_SEM_TEXTO =
  "A consulta ao DataJud traz só os andamentos do processo (datas e nomes dos atos), não o texto da decisão. " +
  "Para ver a decisão explicada em linguagem simples, envie o PDF ou uma foto da decisão.";

export type FraseDoProcesso = { texto: string; fonte: string };

// Perguntas sobre a situação do processo consultado: fase, andamentos, decisão recente, prazo, "o que fazer agora".
// Pergunta sobre um termo ("O que é recurso ordinário?") não entra: vai só para a lei e a jurisprudência.
const SOBRE_O_PROCESSO = /\b(meu processo|o processo|desse processo|deste processo|processo consultado|em que fase|qual fase|que etapa|qual etapa|andamento|ultimas movimentac|ultima movimentac|situacao|em que pe|o que aconteceu|preciso fazer|devo fazer|o que fazer|prazo|ultima decisao|decisao recente|foi decidido|publicacao)/;

/**
 * Resposta do chat a partir da consulta ao DataJud, sem LLM: as frases por regras que o "Meu processo" já mostra, cada
 * uma com a movimentação que a sustenta. Vazio quando não há processo consultado ou a pergunta não é sobre ele.
 */
export function respostaDoProcesso(pergunta: string, processo: Processo | null): FraseDoProcesso[] {
  if (!processo || !SOBRE_O_PROCESSO.test(semAcento(pergunta))) return [];
  const explicacao = processo.explicacao;
  if (!explicacao) {
    return [{ texto: `O DataJud não trouxe andamentos com data para o processo ${processo.numero}, então não dá para dizer em que fase ele está.`,
      fonte: `DataJud · ${processo.tribunal}` }];
  }
  const movs = new Map<string, { nome: string; data_exibicao: string }>();
  for (const m of Object.values(explicacao.citadas ?? {})) movs.set(m.id, m);
  for (const m of [...explicacao.linha_do_tempo, explicacao.ultima]) movs.set(m.id, m);
  const frases = explicacao.resumo.map((a) => {
    const citadas = a.refs.map((r) => movs.get(r)).filter((m): m is { nome: string; data_exibicao: string } => !!m)
      .map((m) => `${m.nome} (${m.data_exibicao})`).join("; ");
    return { texto: a.texto, fonte: citadas ? `DataJud · ${citadas}` : a.fonte ?? `DataJud · ${processo.tribunal}` };
  });
  frases.push({
    texto: "O DataJud mostra só os andamentos, não o texto das decisões. O Lexai não diz o que fazer no seu caso: confirme prazos e próximos passos com o advogado do processo, a Defensoria Pública ou o sindicato.",
    fonte: "Lexai · limites da consulta ao DataJud",
  });
  return frases;
}
