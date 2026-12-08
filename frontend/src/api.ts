import { cabecalhosAuth } from "./auth";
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
  return criarTarefa("/api/tarefas/documentos", { body: corpo, headers: cabecalhosAuth() });
}

export function enviarPergunta(pergunta: string, documentoId: string | null) {
  return criarTarefa("/api/tarefas/perguntas", {
    headers: { "Content-Type": "application/json", ...cabecalhosAuth() },
    body: JSON.stringify({ pergunta, documento_id: documentoId }),
  });
}

/** Acompanha a tarefa por SSE. Devolve a função que encerra a conexão.
 *  Usa `fetch` porque o `EventSource` não envia o cabeçalho de autorização, e só o dono lê a tarefa de uma conta. */
export function acompanhar(tarefaId: string, receber: (evento: Evento) => void): () => void {
  const controle = new AbortController();
  const cabecalhos = cabecalhosAuth();
  let ultimo = 0;
  let falhas = 0;
  let fim = false;
  const encerrar = (evento: Evento) => {
    fim = true;
    receber(evento);
  };
  const caiu = (mensagem: string) => encerrar({ tipo: "erro", mensagem, o_que_fazer: "Tente de novo." });

  async function conectar() {
    try {
      const r = await fetch(`/api/tarefas/${tarefaId}/eventos?ultimo_ordem=${ultimo}`, {
        headers: { Accept: "text/event-stream", ...cabecalhos },
        signal: controle.signal,
      });
      if (r.status >= 400 && r.status < 500) return caiu("Sua sessão não permite acompanhar esta tarefa.");
      if (!r.ok || !r.body) throw new Error(`HTTP ${r.status}`);
      const leitor = r.body.getReader();
      const texto = new TextDecoder();
      let resto = "";
      while (!fim) {
        const { done, value } = await leitor.read();
        if (done) break;
        const linhas = (resto + texto.decode(value, { stream: true })).split(/\r?\n/);
        resto = linhas.pop() ?? "";
        for (const linha of linhas) {
          if (fim || !linha.startsWith("data:")) continue;
          const evento = JSON.parse(linha.slice(5)) as Evento & { seq?: number };
          if (evento.seq) {
            if (evento.seq <= ultimo) continue;
            ultimo = evento.seq;
          }
          falhas = 0;
          if (evento.tipo === "concluido" || evento.tipo === "erro") encerrar(evento);
          else receber(evento);
        }
      }
    } catch {
      if (controle.signal.aborted) return;
    }
    if (fim || controle.signal.aborted) return;
    falhas += 1;
    if (falhas >= 5) return caiu("A conexão com o servidor caiu.");
    window.setTimeout(() => void conectar(), 1500);
  }

  void conectar();
  return () => {
    fim = true;
    controle.abort();
  };
}

export type Movimento = { data: string | null; nome: string; complementos: string[]; rotulo?: string | null; significado?: string | null };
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
export type AfirmacaoDataJud = { texto: string; refs: string[]; fonte?: string };
export type MovimentoExplicado = { id: string; data_exibicao: string; nome: string; rotulo?: string; categoria?: string; significado: string };
/** Explicação por regras dos andamentos (comum/explicacao_processual.py): sem LLM, cada frase aponta as movimentações. */
export type ExplicacaoDataJud = {
  resumo: AfirmacaoDataJud[];
  ultima: MovimentoExplicado;
  linha_do_tempo: MovimentoExplicado[];
  relacoes: AfirmacaoDataJud[];
  permitem_concluir: AfirmacaoDataJud[];
  nao_permitem_concluir: string[];
  total_movimentacoes: number;
  citadas?: Record<string, { id: string; nome: string; data_exibicao: string }>;
};
export type Processo = {
  numero: string; tribunal: string; encontrado: boolean; instancias: Instancia[]; avisos: string[];
  explicacao?: ExplicacaoDataJud | null;
};

export async function consultarProcesso(numero: string): Promise<Processo> {
  let r: Response;
  try {
    r = await fetch("/api/processos/consultar", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...cabecalhosAuth() },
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

/** Catálogo de fases (RF05), servido pelo backend a partir de corpus/catalogo_fases.yml. Informação geral, sem prazo do caso. */
export type FaseCatalogo = {
  id: string;
  titulo: string;
  resumo: string;
  exige_advogado: boolean;
  aviso_sumula_425?: string;
  proximos_passos_possiveis: string[];
};
export type CatalogoFases = { status: string; fases: FaseCatalogo[] };

export async function catalogoFases(): Promise<CatalogoFases | null> {
  try {
    const r = await fetch("/api/catalogo/fases");
    if (!r.ok) return null;
    const corpo = await r.json();
    return Array.isArray(corpo?.fases) ? (corpo as CatalogoFases) : null;
  } catch {
    return null;
  }
}
