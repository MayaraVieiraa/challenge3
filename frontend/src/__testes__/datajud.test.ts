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
