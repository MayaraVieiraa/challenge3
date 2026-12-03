import type { Evento } from "./eventos";

export type FaseCatalogo = {
  id: string;
  titulo: string;
  resumo: string;
  exige_advogado?: boolean;
  aviso_sumula_425?: string;
  proximos_passos_possiveis?: string[];
};

export type ChecklistItem = {
  id?: string;
  titulo?: string;
  fase?: string;
  itens: string[];
};

export type FraseEvento = Extract<Evento, { tipo: "frase" }>;

export type FonteAgrupada = {
  id: string;
  fonte: string;
  trecho_texto: string;
  ordens: number[];
};

export type DocumentoSessao = {
  id: string;
  nome: string;
  enviadoEm: string;
  guardar: boolean;
  etapaAtual: string;
  processando: boolean;
  frases: FraseEvento[];
  avisos: string[];
  erro?: { mensagem: string; o_que_fazer: string };
};

export function limparMarkdown(texto: string): string {
  return (texto || "")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/__(.*?)__/g, "$1")
    .replace(/(^|\s)\*([^*\n]+)\*/g, "$1$2")
    .replace(/[ \t]{2,}/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export function limparTextoFonte(texto: string): string {
  const limpo = limparMarkdown(texto);
  const m = limpo.match(/^(Art\.?\s*\d+[\wº°.-]*)\s+([\s\S]+?)\s+\1$/i);
  if (m) {
    return `${m[1]} ${m[2]}`.trim();
  }
  return limpo;
}

export function agruparFontes(frases: FraseEvento[]): FonteAgrupada[] {
  const mapa = new Map<string, FonteAgrupada>();
  for (const f of frases) {
    const chave = f.trecho_id || f.fonte;
    const existente = mapa.get(chave);
    if (existente) {
      existente.ordens.push(f.ordem);
    } else {
      mapa.set(chave, {
        id: chave,
        fonte: f.fonte,
        trecho_texto: limparTextoFonte(f.trecho_texto),
        ordens: [f.ordem],
      });
    }
  }
  return Array.from(mapa.values());
}

export function traduzirEtapa(etapa: string): string {
  const mapa: Record<string, string> = {
    na_fila: "Na fila para análise...",
    lendo: "Lendo o documento (PDF/OCR)...",
    classificando: "Organizando os trechos do documento...",
    buscando: "Buscando nas fontes jurídicas...",
    escrevendo: "Redigindo explicação em linguagem simples...",
    verificando: "Conferindo cada frase com as fontes...",
  };
  return mapa[etapa] ?? `Processando (${etapa})...`;
}

function headersAuth(token: string): HeadersInit {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function autenticar(
  modo: "login" | "registrar",
  email: string,
  senha: string,
): Promise<{ conta_id: string; access_token: string }> {
  const rota = modo === "login" ? "/api/auth/login" : "/api/auth/registrar";
  const r = await fetch(rota, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, senha }),
  });
  const dados = await r.json().catch(() => ({}));
  if (!r.ok) {
    throw new Error(dados.detail ?? "Não foi possível autenticar.");
  }
  return dados;
}

export async function sairSessao(token: string): Promise<void> {
  if (!token) return;
  await fetch("/api/auth/logout", { method: "POST", headers: headersAuth(token) }).catch(() => {});
}

export async function apagarDadosConta(token: string): Promise<void> {
  const r = await fetch("/api/conta/meus-dados", { method: "DELETE", headers: headersAuth(token) });
  if (!r.ok) {
    const dados = await r.json().catch(() => ({}));
    throw new Error(dados.detail ?? "Não foi possível apagar os dados.");
  }
}

export async function carregarFases(): Promise<FaseCatalogo[]> {
  const r = await fetch("/api/catalogo/fases");
  if (!r.ok) return [];
  const d = await r.json().catch(() => ({}));
  return Array.isArray(d?.fases) ? d.fases : [];
}

export async function carregarChecklists(): Promise<ChecklistItem[]> {
  const r = await fetch("/api/catalogo/checklists");
  if (!r.ok) return [];
  const d = await r.json().catch(() => ({}));
  return Array.isArray(d?.por_pedido) ? d.por_pedido : [];
}

export async function enviarDocumentoApi(
  arquivo: File,
  guardar: boolean,
  token: string,
): Promise<{ tarefa_id: string; aviso: string }> {
  const corpo = new FormData();
  corpo.append("arquivo", arquivo);
  corpo.append("guardar", String(guardar));
  const r = await fetch("/api/tarefas/documentos", {
    method: "POST",
    headers: headersAuth(token),
    body: corpo,
  });
  const dados = await r.json().catch(() => ({}));
  if (!r.ok) {
    throw new Error(dados.detail ?? "Falha ao enviar o documento.");
  }
  return dados;
}

export async function enviarPerguntaApi(
  pergunta: string,
  token: string,
  documentoId?: string | null,
): Promise<{ tarefa_id: string; aviso: string }> {
  const r = await fetch("/api/tarefas/perguntas", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headersAuth(token) },
    body: JSON.stringify({ pergunta, documento_id: documentoId ?? null }),
  });
  const dados = await r.json().catch(() => ({}));
  if (!r.ok) {
    throw new Error(dados.detail ?? "Falha ao enviar a pergunta.");
  }
  return dados;
}

export function acompanharSSE(
  tarefaId: string,
  token: string,
  callbacks: {
    onEvento: (ev: Evento) => void;
    onErro?: (mensagem: string) => void;
  },
): () => void {
  let ultimoOrdem = -1;
  let encerrado = false;
  let cancelado = false;
  let tentativas = 0;
  let timer: number | undefined;
  let controller = new AbortController();

  const conectar = async () => {
    if (encerrado || cancelado) return;
    controller = new AbortController();
    try {
      const resp = await fetch(`/api/tarefas/${tarefaId}/eventos?ultimo_ordem=${ultimoOrdem}`, {
        headers: { Accept: "text/event-stream", ...headersAuth(token) },
        signal: controller.signal,
      });
      if (!resp.ok || !resp.body) {
        if (resp.status >= 400 && resp.status < 500) {
          const err = await resp.json().catch(() => ({}));
          encerrado = true;
          callbacks.onErro?.(err.detail ?? "Não foi possível acompanhar esta tarefa.");
          return;
        }
        throw new Error(`HTTP ${resp.status}`);
      }

      tentativas = 0;
      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (!encerrado && !cancelado) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const blocos = buffer.split(/\r?\n\r?\n/);
        buffer = blocos.pop() ?? "";
        for (const bloco of blocos) {
          for (const linha of bloco.split(/\r?\n/)) {
            if (!linha.startsWith("data:")) continue;
            const bruto = linha.slice(5).trim();
            if (!bruto) continue;
            try {
              const ev = JSON.parse(bruto) as Evento & { seq?: number };
              // `seq` numera todos os eventos da tarefa (worker/publicacao.py); é o que o banco guarda em
              // resultados.ordem. Na reconexão o backend reenvia só o que veio depois do último `seq` recebido.
              if (typeof ev.seq === "number") {
                if (ev.seq <= ultimoOrdem) continue; // já recebido antes da queda
                ultimoOrdem = ev.seq;
              }
              callbacks.onEvento(ev);
              if (ev.tipo === "concluido" || ev.tipo === "erro") {
                encerrado = true;
                return;
              }
            } catch {
              // ignora frames SSE incompletos
            }
          }
        }
      }

      if (!encerrado && !cancelado && tentativas < 8) {
        tentativas += 1;
        timer = window.setTimeout(conectar, 1500);
      }
    } catch {
      if (cancelado || encerrado) return;
      if (tentativas < 8) {
        tentativas += 1;
        timer = window.setTimeout(conectar, 1500);
      } else {
        callbacks.onErro?.("Conexão interrompida ao acompanhar a resposta.");
      }
    }
  };

  void conectar();

  return () => {
    cancelado = true;
    if (timer !== undefined) window.clearTimeout(timer);
    controller.abort();
  };
}
