import type { Evento } from "./eventos";

/** Documento enviado nesta sessão. Sem contas, o histórico vive só na memória da página. */
export type DocumentoEnviado = { tarefaId: string; nome: string; arquivo: File; enviadoEm: Date; eventos: Evento[] };
export type Atividade = { id: number; titulo: string; detalhe: string; pagina: string; quando: Date; lida: boolean };
export type PerguntaPendente = { id: number; texto: string; documentoId: string | null };

export const TAMANHO_MAXIMO = 20 * 2 ** 20;

export const temFrases = (d: DocumentoEnviado) => d.eventos.some((e) => e.tipo === "frase");

export function situacao(d: DocumentoEnviado): "analisando" | "concluido" | "falhou" {
  if (d.eventos.some((e) => e.tipo === "erro")) return "falhou";
  return d.eventos.some((e) => e.tipo === "concluido") ? "concluido" : "analisando";
}

/** Acórdão inventado, servido pelo próprio app, que passa pela análise real. */
export async function documentoDeExemplo(): Promise<File> {
  const r = await fetch("/documento-exemplo.pdf");
  if (!r.ok) throw new Error("Não encontrei o documento de exemplo.");
  return new File([await r.blob()], "exemplo-ficticio.pdf", { type: "application/pdf" });
}

export function baixar(arquivo: File) {
  const url = URL.createObjectURL(arquivo);
  const link = document.createElement("a");
  link.href = url;
  link.download = arquivo.name;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const semAcento = (t: string) => t.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
