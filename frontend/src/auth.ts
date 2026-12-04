import { VERSAO_TERMOS } from "./termos";

/**
 * Contas de verdade (API do Lexai: senha com Argon2 e sessão que expira) e o modo demonstração, sem conta.
 * O token fica só na memória da página: recarregar encerra a sessão, e nada fica no armazenamento do navegador.
 */
export type Usuario = {
  nome: string;
  email: string;
  perfil: "conta" | "demonstracao";
  termosPendentes?: boolean;
};

export const USUARIO_DEMONSTRACAO: Usuario = { nome: "Ana Ferreira", email: "ana@exemplo.com", perfil: "demonstracao" };

export class FalhaDeLogin extends Error {}

let token = "";

export const cabecalhosAuth = (): Record<string, string> => (token ? { Authorization: `Bearer ${token}` } : {});

async function chamar(url: string, init: RequestInit): Promise<Record<string, unknown>> {
  let r: Response;
  try {
    r = await fetch(url, init);
  } catch {
    throw new FalhaDeLogin("Não consegui falar com o servidor. Tente de novo.");
  }
  const corpo = await r.json().catch(() => null);
  if (!r.ok) {
    throw new FalhaDeLogin(typeof corpo?.detail === "string" ? corpo.detail : `O servidor recusou o pedido (erro ${r.status}).`);
  }
  return corpo ?? {};
}

async function abrirSessao(rota: string, email: string, senha: string, extra: Record<string, string> = {}): Promise<Usuario> {
  const limpo = email.trim().toLowerCase();
  const corpo = await chamar(rota, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: limpo, senha, ...extra }),
  });
  token = String(corpo.access_token ?? "");
  return { nome: limpo.split("@")[0], email: limpo, perfil: "conta", termosPendentes: corpo.termos_pendentes === true };
}

export const entrar = (email: string, senha: string) => abrirSessao("/api/auth/login", email, senha);

/** Só chame depois de a pessoa marcar o aceite: a versão enviada fica registrada no servidor. */
export const criarConta = (email: string, senha: string) =>
  abrirSessao("/api/auth/registrar", email, senha, { versao_termos: VERSAO_TERMOS });

export async function aceitarTermos(): Promise<void> {
  await chamar("/api/conta/aceitar-termos", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...cabecalhosAuth() },
    body: JSON.stringify({ versao_termos: VERSAO_TERMOS }),
  });
}

export async function entrarDemonstracao(): Promise<Usuario> {
  token = "";
  return USUARIO_DEMONSTRACAO;
}

export async function sair(): Promise<void> {
  const cabecalhos = cabecalhosAuth();
  token = "";
  if (cabecalhos.Authorization) await fetch("/api/auth/logout", { method: "POST", headers: cabecalhos }).catch(() => {});
}

/** Apaga no servidor a conta e tudo o que é dela (documentos, trechos, respostas, sessões). */
export async function apagarMeusDados(): Promise<void> {
  await chamar("/api/conta/meus-dados", { method: "DELETE", headers: cabecalhosAuth() });
  token = "";
}

export const iniciais = (nome: string) =>
  nome.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join("");

export const primeiroNome = (nome: string) => nome.split(/\s+/)[0];
