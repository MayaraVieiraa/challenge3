import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";

import { apagarMeusDados, cabecalhosAuth, criarConta, entrar, FalhaDeLogin, iniciais, sair } from "../auth";
import type { DocumentoEnviado } from "../estado";
import { semAcento, situacao } from "../estado";
import type { Evento } from "../eventos";
import { dataBr, etapas, leitura, principal } from "../painel";
import { VERSAO_TERMOS } from "../termos";

const doc = (eventos: Evento[], nome = "a.pdf"): DocumentoEnviado => ({
  tarefaId: nome, nome, arquivo: new File([], nome), enviadoEm: new Date(0), eventos,
});
const frase = (ordem: number, texto: string, fonte: string): Evento => ({
  tipo: "frase", ordem, texto, fonte, trecho_id: `t${ordem}`, trecho_texto: "trecho",
});

describe("situação do documento", () => {
  it("analisando, concluído e falhou", () => {
    expect(situacao(doc([{ tipo: "status", etapa: "lendo" }]))).toBe("analisando");
    expect(situacao(doc([{ tipo: "concluido", versoes: {} }]))).toBe("concluido");
    // erro vence concluído: falha técnica nunca aparece como resposta válida
    expect(situacao(doc([{ tipo: "concluido", versoes: {} }, { tipo: "erro", mensagem: "x", o_que_fazer: "y" }])))
      .toBe("falhou");
  });

  it("o documento principal é o primeiro com frases", () => {
    const vazio = doc([], "vazio.pdf");
    const comFrase = doc([frase(0, "Oi.", "CLT, Art. 477")], "b.pdf");
    expect(principal([vazio, comFrase])?.nome).toBe("b.pdf");
    expect(principal([])).toBeNull();
  });
});

describe("painel", () => {
  it("formata datas sem inventar", () => {
    expect(dataBr("2025-03-07T10:00:00")).toBe("07/03/2025");
    expect(dataBr("20250307")).toBe("07/03/2025");
    expect(dataBr(null)).toBe("sem data");
    expect(dataBr("ontem")).toBe("ontem");
  });

  it("separa resumo do documento, próximos passos e fundamentos pela etapa 'buscando'", () => {
    const d = doc([
      frase(0, "Sobre horas extras, o pedido foi negado nesta sentença.", "Seu documento, p. 2"),
      frase(1, "Depois da sentença costuma vir o prazo de recurso.", "Catálogo de fases"),
      { tipo: "status", etapa: "buscando" },
      frase(2, "A CLT fixa dez dias para pagar as verbas.", "CLT, Art. 477"),
    ]);
    const l = leitura(d);
    expect(l.resumo.map((f) => f.ordem)).toEqual([0]);
    expect(l.pedidos).toEqual([expect.objectContaining({ nome: "Horas extras", resultado: "foi negado" })]);
    expect(l.proximos.map((f) => f.ordem)).toEqual([1]);
    expect(l.fundamentos.map((f) => f.ordem)).toEqual([2]);
  });

  it("linha do tempo sem processo nem documento fica toda 'Sem registro'", () => {
    const e = etapas(null, null);
    expect(e.map((x) => x.detalhe)).toEqual(Array(4).fill("Sem registro"));
    expect(e.every((x) => x.estado === "next")).toBe(true);
  });

  it("linha do tempo usa só datas do processo consultado", () => {
    const processo = {
      instancias: [{ ajuizamento: "2024-01-10", movimentos: [{ nome: "Audiência de instrução", data: "2024-05-02" }] }],
    } as never;
    const e = etapas(processo, null);
    expect(e[0]).toEqual({ nome: "Ajuizamento", detalhe: "10/01/2024", estado: "done" });
    expect(e[1]).toEqual({ nome: "Audiência", detalhe: "02/05/2024", estado: "current" });
    expect(e[2].detalhe).toBe("Sem registro");
  });

  it("compara sem acento", () => {
    expect(semAcento("Acórdão")).toBe("acordao");
  });
});

describe("contas", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("criar conta envia a versão dos termos e guarda o token só na memória", async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ access_token: "abc" }), { status: 200 }));
    vi.stubGlobal("fetch", fetch);
    const u = await criarConta(" Ana@Exemplo.com ", "senha-forte");
    expect(u).toMatchObject({ email: "ana@exemplo.com", perfil: "conta", termosPendentes: false });
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toMatchObject({ versao_termos: VERSAO_TERMOS });
    expect(cabecalhosAuth()).toEqual({ Authorization: "Bearer abc" });
    await sair();
    expect(cabecalhosAuth()).toEqual({});
  });

  it("mostra a mensagem do servidor quando o login é recusado", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "E-mail ou senha incorretos." }), { status: 401 })));
    await expect(entrar("a@b.com", "x")).rejects.toThrow("E-mail ou senha incorretos.");
  });

  it("servidor fora do ar vira mensagem amigável", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(entrar("a@b.com", "x")).rejects.toBeInstanceOf(FalhaDeLogin);
  });

  it("apagar meus dados encerra a sessão", async () => {
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ access_token: "tok" }), { status: 200 }))
      .mockResolvedValueOnce(new Response("{}", { status: 200 })));
    await entrar("a@b.com", "x");
    await apagarMeusDados();
    expect(cabecalhosAuth()).toEqual({});
  });

  it("iniciais", () => {
    expect(iniciais("Ana Ferreira Souza")).toBe("AF");
  });
});

describe("termos", () => {
  it("a versão dos termos é a mesma no app e no servidor", () => {
    const banco = readFileSync(resolve(__dirname, "../../../backend/banco.py"), "utf-8");
    expect(banco).toContain(`VERSAO_TERMOS = "${VERSAO_TERMOS}"`);
  });
});
