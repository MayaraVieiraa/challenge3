import { useState } from "react";
import type { FormEvent } from "react";
import { criarConta, entrar, entrarDemonstracao, FalhaDeLogin } from "./auth";
import type { Usuario } from "./auth";

const CAMPO = "min-h-12 w-full rounded-lg border border-[#aebfb5] bg-white px-3 text-base font-normal";

export function Login({ aoEntrar }: { aoEntrar: (usuario: Usuario) => void }) {
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [mostrar, setMostrar] = useState(false);
  const [entrando, setEntrando] = useState(false);
  const [erro, setErro] = useState("");
  const [novo, setNovo] = useState(false);
  const [aceito, setAceito] = useState(false);

  async function autenticar(acao: () => Promise<Usuario>) {
    setEntrando(true);
    setErro("");
    try {
      aoEntrar(await acao());
    } catch (e) {
      setErro(e instanceof FalhaDeLogin ? e.message : "Não consegui entrar agora. Tente de novo.");
      setEntrando(false);
    }
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    void autenticar(() => (novo ? criarConta(email, senha) : entrar(email, senha)));
  }

  return (
    <main className="mx-auto grid max-w-5xl items-center gap-10 px-6 py-14 md:grid-cols-2 md:py-24">
      <div>
        <span className="text-sm font-semibold tracking-widest text-[#276b58]">BEM-VINDO AO LEXAI</span>
        <h1 className="mt-4 text-4xl font-bold leading-tight">Mais clareza para acompanhar seus direitos.</h1>
        <p className="mt-5 text-base leading-7 text-[#52665d]">
          Entre para acompanhar um processo, consultar documentos e conversar com o assistente.
        </p>
        <p className="mt-7 text-sm leading-6 text-[#52665d]">Protótipo acadêmico. Não use dados sensíveis nem sua senha real.</p>
      </div>
      <section className="rounded-2xl border border-[#dce4df] bg-white p-6 shadow-sm sm:p-9" aria-labelledby="login-titulo">
        <h2 id="login-titulo" className="text-2xl font-bold">{novo ? "Criar conta" : "Entrar"}</h2>
        <form className="mt-6 grid gap-5" onSubmit={enviar}>
          <label className="grid gap-2 text-sm font-semibold" htmlFor="login-email">
            E-mail
            <input id="login-email" type="email" autoComplete="username" required value={email} disabled={entrando}
              onChange={(e) => { setEmail(e.target.value); setErro(""); }} className={CAMPO}
              aria-invalid={Boolean(erro)} aria-describedby={erro ? "login-erro" : undefined} />
          </label>
          <div className="grid gap-2">
            <label className="text-sm font-semibold" htmlFor="login-senha">Senha</label>
            <div className="flex gap-2">
              <input id="login-senha" type={mostrar ? "text" : "password"} autoComplete={novo ? "new-password" : "current-password"} required minLength={novo ? 8 : undefined}
                value={senha} disabled={entrando} onChange={(e) => { setSenha(e.target.value); setErro(""); }}
                className={CAMPO} aria-invalid={Boolean(erro)} aria-describedby={erro ? "login-erro" : undefined} />
              <button type="button" onClick={() => setMostrar((v) => !v)} aria-pressed={mostrar} aria-controls="login-senha"
                className="min-h-12 rounded-lg border border-[#b8c9bf] bg-white px-3 text-sm font-semibold text-[#245544]">
                {mostrar ? "Ocultar" : "Mostrar"}
              </button>
            </div>
          </div>
          {erro && <p id="login-erro" role="alert" className="rounded-lg bg-[#fbeceb] p-3 text-sm text-[#96362e]">{erro}</p>}
          {novo && (
            <label className="flex items-start gap-3 text-sm leading-6 text-[#52665d]">
              <input type="checkbox" required checked={aceito} onChange={(e) => setAceito(e.target.checked)} className="mt-1 h-5 w-5" />
              Concordo que o Lexai guarde meu e-mail, a senha protegida (Argon2) e o registro das minhas tarefas. Documentos só são guardados se eu marcar essa opção no envio. Posso apagar tudo em “Meu perfil”.
            </label>
          )}
          <button type="submit" disabled={entrando} className="min-h-12 rounded-lg bg-[#176b58] px-4 text-sm font-semibold text-white disabled:opacity-70">
            {entrando ? "Aguarde..." : novo ? "Criar conta" : "Entrar"}
          </button>
          <button type="button" disabled={entrando} onClick={() => { setNovo((v) => !v); setErro(""); }}
            className="min-h-11 text-sm font-semibold text-[#245544] underline">
            {novo ? "Já tenho conta" : "Criar uma conta"}
          </button>
        </form>
        <div className="mt-6 border-t border-[#dce4df] pt-5">
          <button type="button" disabled={entrando} onClick={() => void autenticar(entrarDemonstracao)}
            className="min-h-11 w-full rounded-lg border border-[#b8c9bf] bg-white px-4 text-sm font-semibold text-[#245544]">
            Explorar a demonstração
          </button>
          <p className="mt-3 text-sm leading-6 text-[#52665d]">Sem senha, com o perfil fictício de Ana Ferreira. Há um documento de exemplo para testar a análise.</p>
        </div>
      </section>
    </main>
  );
}
