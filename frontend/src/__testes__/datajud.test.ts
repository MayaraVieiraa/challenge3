import { describe, expect, it } from "vitest";

import type { Processo } from "../api";
import type { DocumentoEnviado } from "../estado";
import type { Evento } from "../eventos";
import { avisosDoDocumento, DATAJUD_SEM_TEXTO, etapas, faseDoCatalogo } from "../painel";

const processo = (movimentos: { nome: string; data: string }[], ajuizamento = "2024-01-10"): Processo => ({
  numero: "0000000-00.2024.5.10.0001", tribunal: "TRT10", encontrado: true, avisos: [],
  instancias: [{ grau: "G1", classe: null, orgao_julgador: null, assuntos: [], ajuizamento, atualizado_em: null,
    total_movimentos: movimentos.length, movimentos: movimentos.map((m) => ({ ...m, complementos: [] })) }],
});
const atual = (p: Processo | null) => etapas(p, null).find((e) => e.estado === "current");
const doc = (eventos: Evento[]): DocumentoEnviado => ({
  tarefaId: "t", nome: "captura.png", arquivo: new File([], "captura.png"), enviadoEm: new Date(0), eventos,
});

describe("fase do catálogo a partir do DataJud", () => {
  it("só ajuizamento → petição inicial", () => {
    const p = processo([]);
    expect(faseDoCatalogo(p, atual(p))).toBe("peticao_inicial");
  });

  it("audiência → audiência; sentença → sentença; recurso → recurso", () => {
    const aud = processo([{ nome: "Audiência de conciliação", data: "2024-03-01" }]);
    expect(faseDoCatalogo(aud, atual(aud))).toBe("audiencia");
    const sent = processo([{ nome: "Audiência", data: "2024-03-01" }, { nome: "Procedência em parte", data: "2024-06-01" }]);
    expect(faseDoCatalogo(sent, atual(sent))).toBe("sentenca");
    const rec = processo([{ nome: "Procedência", data: "2024-06-01" }, { nome: "Recurso ordinário", data: "2024-07-01" }]);
    expect(faseDoCatalogo(rec, atual(rec))).toBe("recurso");
  });

  it("andamento de execução vence as demais etapas", () => {
    const p = processo([{ nome: "Recurso ordinário", data: "2024-07-01" }, { nome: "Iniciada a liquidação por cálculos", data: "2025-01-01" }]);
    expect(faseDoCatalogo(p, atual(p))).toBe("execucao");
  });

  it("sem consulta ao DataJud não há fase", () => {
    expect(faseDoCatalogo(null, undefined)).toBeNull();
  });

  it("o texto sobre o DataJud diz que a decisão não vem na consulta", () => {
    expect(DATAJUD_SEM_TEXTO).toMatch(/não o texto da decisão/);
  });
});

describe("aviso do worker para arquivo sem leitura", () => {
  it("captura de tela recusada mostra o aviso do worker", () => {
    const d = doc([
      { tipo: "aviso", categoria: "nova_foto", texto: "Não reconheci uma decisão nesta imagem. Envie o PDF ou uma foto da página." },
      { tipo: "concluido", versoes: {} },
    ]);
    expect(avisosDoDocumento(d)).toEqual(["Não reconheci uma decisão nesta imagem. Envie o PDF ou uma foto da página."]);
  });

  it("falha técnica mostra a mensagem e o que fazer", () => {
    const d = doc([{ tipo: "erro", mensagem: "Não consegui ler o arquivo.", o_que_fazer: "Tente de novo." }]);
    expect(avisosDoDocumento(d)).toEqual(["Não consegui ler o arquivo. Tente de novo."]);
  });

  it("documento com explicação não mostra aviso de falha", () => {
    const d = doc([{ tipo: "frase", ordem: 0, texto: "Oi.", fonte: "CLT, Art. 477", trecho_id: "t", trecho_texto: "x" },
      { tipo: "aviso", categoria: "incerteza", texto: "Confira." }]);
    expect(avisosDoDocumento(d)).toEqual([]);
  });

  it("aviso repetido aparece uma vez só", () => {
    const aviso: Evento = { tipo: "aviso", categoria: "nova_foto", texto: "Foto escura." };
    expect(avisosDoDocumento(doc([aviso, aviso]))).toEqual(["Foto escura."]);
  });
});

describe("etapas pela classificação do backend", () => {
  const mov = (id: string, data_exibicao: string, nome: string, categoria: string) =>
    ({ id, data_exibicao, nome, categoria, significado: "" });
  const comExplicacao = (linha: ReturnType<typeof mov>[]): Processo => ({
    ...processo([{ nome: "Distribuição", data: "2026-02-06" }], "2026-02-06"),
    explicacao: {
      resumo: [], relacoes: [], permitem_concluir: [], nao_permitem_concluir: [], total_movimentacoes: linha.length,
      linha_do_tempo: linha.slice(0, -1), ultima: linha[linha.length - 1],
    },
  });

  it("acórdão com nome do tribunal ('Provimento em Parte') conta como recurso, e a decisão fica antes dele", () => {
    const p = comExplicacao([
      mov("M1", "06/02/2026", "Distribuição", "distribuicao"),
      mov("M2", "16/03/2026", "Provimento em Parte", "acordao"),
      mov("M3", "22/05/2026", "Recurso de Revista", "recurso"),
      mov("M4", "03/07/2026", "Remessa", "remessa"),
    ]);
    const e = etapas(p, null);
    expect(e.map((x) => x.detalhe)).toEqual(["06/02/2026", "Sem registro", "Antes do recurso", "22/05/2026"]);
    expect(e[3].estado).toBe("current");
    expect(faseDoCatalogo(p, e[3])).toBe("recurso");
  });

  it("sentença e audiência do 1º grau aparecem com a data do registro", () => {
    const p = comExplicacao([
      mov("M1", "10/01/2026", "Audiência de instrução (realizada)", "audiencia_realizada"),
      mov("M2", "02/06/2026", "Extinção da execução ou do cumprimento da sentença", "sentenca"),
    ]);
    const e = etapas(p, null);
    expect(e[1].detalhe).toBe("10/01/2026");
    expect(e[2]).toEqual({ nome: "Decisão", detalhe: "02/06/2026", estado: "current" });
  });
});

describe("processo em execução", () => {
  it("cumprimento de sentença com liquidação: etapa atual é Execução, não Ajuizamento", () => {
    const p = processo([{ nome: "Liquidação iniciada", data: "2026-02-04" }, { nome: "Distribuição", data: "2026-01-30" }], "2026-01-30");
    p.instancias[0].classe = "Cumprimento de sentença";
    const e = etapas(p, null);
    expect(e.map((x) => x.nome)).toEqual(["Ajuizamento", "Audiência", "Decisão", "Recurso", "Execução"]);
    expect(e.map((x) => x.detalhe)).toEqual(["30/01/2026", "No processo principal", "No processo principal", "No processo principal", "Desde 04/02/2026"]);
    expect(e.map((x) => x.estado)).toEqual(["done", "next", "done", "next", "current"]);
    expect(faseDoCatalogo(p, e[4])).toBe("execucao");
  });

  it("sem execução, continuam as quatro etapas", () => {
    expect(etapas(processo([{ nome: "Audiência", data: "2024-03-01" }]), null)).toHaveLength(4);
  });
});

  it("execução só por andamento (sem classe de cumprimento): decisão fica antes da execução", () => {
    const e = etapas(processo([{ nome: "Penhora", data: "2025-03-01" }, { nome: "Procedência", data: "2024-06-01" }]), null);
    expect(e[2]).toEqual({ nome: "Decisão", detalhe: "01/06/2024", estado: "done" });
    expect(e[4]).toEqual({ nome: "Execução", detalhe: "Desde 01/03/2025", estado: "current" });
  });

it("agravo de petição: recurso de 2026 depois do cumprimento de 2024 → etapa atual é Recurso, não Execução", () => {
  const p = processo([{ nome: "Recurso de Revista", data: "2026-05-22" }], "2026-02-06");
  p.instancias.push({ ...p.instancias[0], grau: "G1", classe: "Cumprimento de sentença", ajuizamento: "2024-11-26", movimentos: [] });
  const e = etapas(p, null);
  expect(e.find((x) => x.estado === "current")).toEqual({ nome: "Recurso", detalhe: "22/05/2026", estado: "current" });
  expect(e[4].detalhe).toBe("Desde 26/11/2024");
  expect(faseDoCatalogo(p, e[3])).toBe("recurso");
});

it("documento com acórdão continua sendo a etapa atual mesmo com ajuizamento datado", () => {
  const p = processo([], "2024-01-10");
  const doc = { tarefaId: "t", nome: "a.pdf", arquivo: new File([], "a.pdf"), enviadoEm: new Date(0),
    eventos: [{ tipo: "frase", ordem: 0, texto: "Este é um acórdão do TRT.", fonte: "Seu documento", trecho_id: "x" }] } as never;
  const e = etapas(p, doc);
  expect(e.find((x) => x.estado === "current")?.nome).toBe("Recurso");
});
