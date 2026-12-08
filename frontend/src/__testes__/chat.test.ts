import { describe, expect, it } from "vitest";

import type { Processo } from "../api";
import { respostaDoProcesso } from "../painel";

const mov = (id: string, data_exibicao: string, nome: string) => ({ id, data_exibicao, nome, categoria: "x", significado: "" });
const processo = (comExplicacao = true): Processo => ({
  numero: "0000000-00.2026.5.10.0001", tribunal: "TRT10", encontrado: true, avisos: [], instancias: [],
  explicacao: comExplicacao ? {
    resumo: [
      { texto: "É um processo de \"Cumprimento de sentença\".", refs: [], fonte: "DataJud · dados do processo (classe, órgão e assuntos)" },
      { texto: "Em 21/09/2026, o juiz registrou uma decisão.", refs: ["M5"] },
      { texto: "A decisão foi publicada em 22/09/2026.", refs: ["M5", "M6"] },
    ],
    ultima: mov("M6", "22/09/2026", "Publicação"),
    linha_do_tempo: [mov("M1", "30/01/2026", "Distribuição")],
    relacoes: [], permitem_concluir: [], nao_permitem_concluir: [], total_movimentacoes: 6,
    citadas: { M5: { id: "M5", nome: "Outras Decisões", data_exibicao: "21/09/2026" } },
  } : null,
});

describe("chat responde sobre o processo consultado pelos andamentos do DataJud", () => {
  it("pergunta sobre a fase traz o resumo com a movimentação de cada frase e o limite no fim", () => {
    const r = respostaDoProcesso("Em que fase está meu processo?", processo());
    expect(r.map((f) => f.fonte)).toEqual([
      "DataJud · dados do processo (classe, órgão e assuntos)",
      "DataJud · Outras Decisões (21/09/2026)",
      "DataJud · Outras Decisões (21/09/2026); Publicação (22/09/2026)",
      "Lexai · limites da consulta ao DataJud",
    ]);
    expect(r.at(-1)?.texto).toMatch(/não diz o que fazer no seu caso/);
  });

  it("'Preciso fazer algo agora?' também usa o processo, sem acento ou com", () => {
    expect(respostaDoProcesso("Preciso fazer algo agora?", processo())).toHaveLength(4);
    expect(respostaDoProcesso("qual a situacao do processo", processo())).toHaveLength(4);
  });

  it("pergunta sobre um termo jurídico não usa o processo", () => {
    expect(respostaDoProcesso("O que é recurso ordinário?", processo())).toEqual([]);
    // perguntas dos botões "Explicar" e "Entender esta fase" são sobre o termo, não sobre o caso
    expect(respostaDoProcesso('O que significa a movimentação "Juntada" em um processo trabalhista?', processo())).toEqual([]);
    expect(respostaDoProcesso("O que significa a fase de execução em um processo trabalhista?", processo())).toEqual([]);
    expect(respostaDoProcesso("Quais foram as últimas movimentações?", processo())).toHaveLength(4);
  });

  it("sem processo consultado, nada; sem andamentos com data, diz que não dá para saber a fase", () => {
    expect(respostaDoProcesso("Em que fase está meu processo?", null)).toEqual([]);
    const r = respostaDoProcesso("Em que fase está meu processo?", processo(false));
    expect(r).toHaveLength(1);
    expect(r[0].texto).toMatch(/não dá para dizer em que fase/);
  });
});
