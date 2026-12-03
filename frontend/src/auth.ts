/**
 * Autenticação provisória, só no navegador, até a integração com o Firebase Authentication.
 * A credencial abaixo é FICTÍCIA e fica visível no código entregue ao navegador: não protege nada, e a API continua
 * sem autenticação. As telas só conhecem `Usuario`, `entrar`, `entrarDemonstracao` e `sair`; na integração, troque o
 * corpo dessas funções.
 */
export type Usuario = {
  nome: string;
  email: string;
  perfil: "admin" | "demonstracao";
};

const CREDENCIAL_FALSA = { email: "admin@gmail.com", senha: "admin12345" };

export const USUARIO_DEMONSTRACAO: Usuario = { nome: "Ana Ferreira", email: "ana@exemplo.com", perfil: "demonstracao" };

export class FalhaDeLogin extends Error {}

export async function entrar(email: string, senha: string): Promise<Usuario> {
  if (email.trim().toLowerCase() !== CREDENCIAL_FALSA.email || senha !== CREDENCIAL_FALSA.senha) {
    // Mesma mensagem para e-mail ou senha errados, como deve continuar com o Firebase.
    throw new FalhaDeLogin("E-mail ou senha incorretos.");
  }
  return { nome: "Administrador", email: CREDENCIAL_FALSA.email, perfil: "admin" };
}

export async function entrarDemonstracao(): Promise<Usuario> {
  return USUARIO_DEMONSTRACAO;
}

export async function sair(): Promise<void> {}

export const iniciais = (nome: string) =>
  nome.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join("");

export const primeiroNome = (nome: string) => nome.split(/\s+/)[0];
