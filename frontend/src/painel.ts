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
  const audiencia = achar(/audiencia/);
  const decisao = achar(/procedencia|improcedencia|sentenca|acordao/);
  const recurso = achar(/recurso|transito em julgado/);
  const achados: [string, string | null][] = [
    ["Ajuizamento", ajuizamento ? dataBr(ajuizamento) : acordao || sentenca ? "Anterior à decisão" : null],
    ["Audiência", audiencia ? dataBr(audiencia.data) : null],
    ["Decisão", decisao ? dataBr(decisao.data) : acordao || sentenca ? "No documento enviado" : null],
    ["Recurso", recurso ? dataBr(recurso.data) : acordao ? "Acórdão no documento" : null],
  ];
  const atual = achados.reduce((ultimo, [, d], i) => (d ? i : ultimo), -1);
  return achados.map(([nome, detalhe], i) => ({
    nome,
    detalhe: detalhe ?? "Sem registro",
    estado: i === atual ? "current" : detalhe ? "done" : "next",
  }));
}
