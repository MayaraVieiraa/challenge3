import type { Evento } from "./eventos";

export const AVISO =
  "O Lexai explica o que o documento diz; não substitui advogado, Defensoria Pública ou o setor de atermação.";

export const ETAPAS: Record<string, string> = {
  na_fila: "Na fila",
  lendo: "Lendo o documento",
  classificando: "Identificando o documento",
  buscando: "Buscando fontes",
  escrevendo: "Escrevendo a explicação",
  verificando: "Verificando as fontes",
};

export function textoEtapa(eventos: Evento[]): string {
  const ultimo = [...eventos].reverse().find((e) => e.tipo === "status");
  if (ultimo?.tipo !== "status") return "Aguardando o processamento";
  const posicao = ultimo.posicao_fila != null ? ` (posição ${ultimo.posicao_fila})` : "";
  return (ETAPAS[ultimo.etapa] ?? ultimo.etapa) + posicao;
}

export const terminou = (eventos: Evento[]) => eventos.some((e) => e.tipo === "concluido" || e.tipo === "erro");

async function criarTarefa(url: string, init: RequestInit): Promise<string> {
  let r: Response;
  try {
    r = await fetch(url, { method: "POST", ...init });
  } catch {
    throw new Error("Não consegui falar com o servidor. Verifique sua conexão e tente de novo.");
  }
  const corpo = await r.json().catch(() => null);
  if (!r.ok || !corpo?.tarefa_id) {
    throw new Error(typeof corpo?.detail === "string" ? corpo.detail : `O servidor não aceitou o pedido (erro ${r.status}).`);
  }
  return corpo.tarefa_id;
}

export function enviarDocumento(arquivo: File, guardar: boolean) {
  const corpo = new FormData();
  corpo.append("arquivo", arquivo);
  corpo.append("guardar", String(guardar));
  return criarTarefa("/api/tarefas/documentos", { body: corpo });
}

export function enviarPergunta(pergunta: string, documentoId: string | null) {
  return criarTarefa("/api/tarefas/perguntas", {
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pergunta, documento_id: documentoId }),
  });
}

/** Acompanha a tarefa por SSE. Devolve a função que encerra a conexão. */
export function acompanhar(tarefaId: string, receber: (evento: Evento) => void): () => void {
  const fonte = new EventSource(`/api/tarefas/${tarefaId}/eventos`);
  let falhas = 0;
  fonte.onmessage = (m) => {
    falhas = 0;
    const evento = JSON.parse(m.data) as Evento;
    if (evento.tipo === "concluido" || evento.tipo === "erro") fonte.close();
    receber(evento);
  };
  // O EventSource reconecta sozinho e o backend reenvia só o que faltou (Last-Event-ID). Desiste após várias falhas.
  fonte.onopen = () => {
    falhas = 0;
  };
  fonte.onerror = () => {
    falhas += 1;
    if (fonte.readyState !== EventSource.CLOSED && falhas < 5) return;
    fonte.close();
    receber({ tipo: "erro", mensagem: "A conexão com o servidor caiu.", o_que_fazer: "Tente de novo." });
  };
  return () => fonte.close();
}

export type Movimento = { data: string | null; nome: string; complementos: string[] };
export type Instancia = {
  grau: string | null;
  classe: string | null;
  orgao_julgador: string | null;
  assuntos: string[];
  ajuizamento: string | null;
  atualizado_em: string | null;
  total_movimentos: number;
  movimentos: Movimento[];
};
export type Processo = { numero: string; tribunal: string; encontrado: boolean; instancias: Instancia[]; avisos: string[] };

export async function consultarProcesso(numero: string): Promise<Processo> {
  let r: Response;
  try {
    r = await fetch("/api/processos/consultar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ numero }),
    });
  } catch {
    throw new Error("Não consegui falar com o servidor. Verifique sua conexão e tente de novo.");
  }
  const corpo = await r.json().catch(() => null);
  if (!r.ok || !corpo?.instancias) {
    throw new Error(typeof corpo?.detail === "string" ? corpo.detail : `A consulta falhou (erro ${r.status}).`);
  }
  return corpo as Processo;
}

export type Servico = { api: boolean; fila: boolean; workers: number };

export async function estadoServico(): Promise<Servico> {
  try {
    const corpo = await (await fetch("/api/ready")).json();
    return { api: true, fila: corpo.redis === "ok", workers: Number(corpo.workers ?? 0) };
  } catch {
    return { api: false, fila: false, workers: 0 };
  }
}
