import { useEffect, useRef, useState } from "react"
import type { FormEvent, ReactNode } from "react"
import { AVISO, acompanhar, enviarDocumento, enviarPergunta } from "./api"
import type { Evento } from "./eventos"
import { apagarMeusDados, iniciais, primeiroNome, sair } from "./auth"
import type { Usuario } from "./auth"
import { Login } from "./Login"
import { Respostas } from "./Respostas"
import { Icon } from "./Icon"
import type { IconName } from "./Icon"
import { TAMANHO_MAXIMO, documentoDeExemplo, temFrases } from "./estado"
import type { Atividade, DocumentoEnviado, PerguntaPendente } from "./estado"
import { Documentos, Glossario, Inicio, MeuProcesso } from "./telas"
import type { Processo } from "./api"
import { respostaDoProcesso } from "./painel"
import type { FraseDoProcesso } from "./painel"

type Mensagem = { id: number; by: "user" | "ai"; text?: string; eventos?: Evento[]; doProcesso?: FraseDoProcesso[] }

/** Resposta pelos andamentos do DataJud, por regras: aparece na hora, antes da resposta da lei e da jurisprudência. */
function RespostaDoProcesso({ numero, frases }: { numero: string; frases: FraseDoProcesso[] }) {
  return (
    <div className="answer">
      <p className="answer-origin">Pelo processo consultado ({numero}), nos andamentos do DataJud:</p>
      {frases.map((f, i) => (
        <div key={i} className="answer-sentence"><p>{f.texto}</p><small className="answer-source">Fonte: {f.fonte}</small></div>
      ))}
    </div>
  )
}

const navItems: { id: string; label: string }[] = [
  { id: "inicio", label: "Início" },
  { id: "processo", label: "Meu processo" },
  { id: "documentos", label: "Documentos" },
  { id: "glossario", label: "Glossário jurídico" },
  { id: "ajuda", label: "Ajuda e segurança" },
]

function NavigationSidebar({
  active,
  setActive,
  mobileOpen,
  close,
  usuario,
}: {
  active: string
  setActive: (id: string) => void
  mobileOpen: boolean
  close: () => void
  usuario: Usuario
}) {
  return (
    <>
      <div
        className={`menu-overlay ${mobileOpen ? "visible" : ""}`}
        onClick={close}
      />
      <aside className={`nav-sidebar ${mobileOpen ? "open" : ""}`}>
        <div className="nav-brand-row">
          <div className="brand">
            <div className="brand-mark"><span>L</span></div>
            <div><strong>LEXAI</strong><small>Entenda seu processo</small></div>
          </div>
          <button className="nav-close" onClick={close} aria-label="Fechar menu">
            <Icon name="close" size={18} />
          </button>
        </div>
        <nav className="main-menu" aria-label="Navegação principal">
          <span className="menu-label">MENU</span>
          {navItems.map((item) => (
            <button
              key={item.id}
              className={active === item.id ? "active" : ""}
              aria-current={active === item.id ? "page" : undefined}
              onClick={() => {
                setActive(item.id)
                close()
              }}
            >
              <span>{item.label}</span>
              {active === item.id && <i />}
            </button>
          ))}
        </nav>
        <div className="nav-security">
          <Icon name="shield" size={17} />
          <div><strong>Protótipo acadêmico</strong><span>Não envie dados sensíveis</span></div>
        </div>
        <button className="nav-profile min-h-11 w-full border-0 bg-white text-left" onClick={() => { setActive("perfil"); close() }} aria-label={`${usuario.nome} — abrir meu perfil`} aria-current={active === "perfil" ? "page" : undefined}>
          <div className="avatar">{iniciais(usuario.nome)}</div>
          <div><strong>{usuario.nome}</strong><span>{usuario.perfil === "conta" ? "Meu perfil" : "Demonstração"}</span></div>
          <Icon name="chevron" size={15} />
        </button>
      </aside>
    </>
  )
}

function ChatSidebar({
  mobileOpen,
  close,
  documentos,
  contexto,
  mudarContexto,
  pendente,
  atendida,
  nome,
  perguntou,
  processo,
}: {
  mobileOpen: boolean
  close: () => void
  documentos: DocumentoEnviado[]
  contexto: string | null
  mudarContexto: (tarefaId: string | null) => void
  pendente: PerguntaPendente | null
  atendida: () => void
  nome: string
  perguntou: () => void
  processo: Processo | null
}) {
  const [question, setQuestion] = useState("")
  const [asking, setAsking] = useState(false)
  const [messages, setMessages] = useState<Mensagem[]>([
    {
      id: 0,
      by: "ai",
      text: `Olá, ${primeiroNome(nome)}. Posso explicar termos jurídicos, a legislação e a jurisprudência. Se você enviar um documento, também respondo sobre ele.`,
    },
  ])
  const [ajuda, setAjuda] = useState(false)
  const fim = useRef<HTMLDivElement>(null)
  const nextId = useRef(1)
  const stop = useRef<() => void>()
  const mounted = useRef(true)
  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      stop.current?.()
    }
  }, [])
  // Os trechos do documento já estão guardados quando a primeira frase sobre ele chega.
  const disponiveis = documentos.filter(temFrases)
  const documentoPronto = disponiveis.find((d) => d.tarefaId === contexto) ?? null
  useEffect(() => {
    if (messages.length > 1) fim.current?.scrollIntoView({ block: "nearest" })
  }, [messages])

  function receive(id: number, event: Evento) {
    setMessages((old) => old.map((m) => (m.id === id ? { ...m, eventos: [...(m.eventos ?? []), event] } : m)))
    if (event.tipo === "concluido" || event.tipo === "erro") setAsking(false)
  }

  async function perguntar(texto: string, documentoId: string | null) {
    const value = texto.trim()
    if (!value || asking) return
    // Pergunta sobre o processo consultado: primeiro o que os andamentos mostram (sem IA), depois a lei e a jurisprudência.
    const doProcesso = documentoId ? [] : respostaDoProcesso(value, processo)
    const id = nextId.current + 2
    nextId.current += 3
    setQuestion("")
    setAsking(true)
    perguntou()
    setMessages((old) => [...old, { id: id - 2, by: "user", text: value },
      ...(doProcesso.length ? [{ id: id - 1, by: "ai" as const, doProcesso }] : []), { id, by: "ai", eventos: [] }])
    try {
      const tarefaId = await enviarPergunta(value, documentoId)
      if (mounted.current) stop.current = acompanhar(tarefaId, (event) => receive(id, event))
    } catch (error) {
      receive(id, { tipo: "erro", mensagem: (error as Error).message, o_que_fazer: "" })
    }
  }

  function ask(e: FormEvent) {
    e.preventDefault()
    void perguntar(question, documentoPronto?.tarefaId ?? null)
  }

  // Pergunta pedida por outra tela (glossário, documentos, processo).
  const ultimaPendente = useRef(0)
  useEffect(() => {
    if (!pendente || ultimaPendente.current === pendente.id) return
    ultimaPendente.current = pendente.id
    if (asking) setQuestion(pendente.texto)
    else void perguntar(pendente.texto, pendente.documentoId)
    atendida()
  }, [pendente])

  return (
    <>
      <div
        className={`mobile-overlay ${mobileOpen ? "visible" : ""}`}
        onClick={close}
      />
      <aside className={`chat-sidebar ${mobileOpen ? "open" : ""}`}>
        <div className="chat-panel-top">
          <div>
            <span>ASSISTENTE IA</span>
            <strong>Converse sobre seu processo</strong>
          </div>
          <button className="sidebar-close" onClick={close} aria-label="Fechar assistente">
            <Icon name="close" size={18} />
          </button>
        </div>

        <div className="chat-identity">
          <div className="assistant-logo">
            <Icon name="spark" size={20} />
          </div>
          <div>
            <h2>Assistente do seu processo</h2>
            <span><i /> {asking ? "Respondendo..." : documentoPronto ? "Respondendo sobre seu documento" : processo ? `Lei, jurisprudência e o processo ${processo.tribunal}` : "Lei e jurisprudência"}</span>
          </div>
          <button type="button" aria-label="Informações sobre o assistente" aria-expanded={ajuda} onClick={() => setAjuda((v) => !v)}><Icon name="help" size={17} /></button>
        </div>

        {ajuda && (
          <p className="chat-help">
            As respostas são geradas por IA a partir da lei, da jurisprudência e, se você escolher, do seu documento. Cada
            frase mostra a fonte. Uma resposta pode levar alguns minutos. Perguntas sobre a fase ou os andamentos do
            processo consultado recebem antes, na hora e sem IA, o que os andamentos do DataJud mostram.
          </p>
        )}
        <label className="chat-context">
          <Icon name="case" size={16} />
          <div>
            <span>Contexto atual</span>
            <select value={documentoPronto?.tarefaId ?? ""} onChange={(e) => mudarContexto(e.target.value || null)}>
              <option value="">Lei e jurisprudência (sem documento)</option>
              {disponiveis.map((d) => <option key={d.tarefaId} value={d.tarefaId}>{d.nome}</option>)}
            </select>
          </div>
        </label>

        <div className="sidebar-chat" aria-live="polite">
          <div className="day-divider"><span>Hoje</span></div>
          {messages.map((message) => (
            <div key={message.id} className={`chat-entry ${message.by}`}>
              {message.by === "ai" && <div className="mini-assistant"><Icon name="spark" size={13} /></div>}
              <div>
                <div className="message">{message.doProcesso && processo ? <RespostaDoProcesso numero={processo.numero} frases={message.doProcesso} />
                  : message.eventos ? <Respostas eventos={message.eventos} /> : message.text}</div>
              </div>
            </div>
          ))}
          <div ref={fim} />
        </div>

        <div className="sidebar-compose">
          <p>PERGUNTAS SUGERIDAS</p>
          <div className="suggestions">
            <button onClick={() => setQuestion("O que é recurso ordinário?")}>O que é recurso ordinário?</button>
            <button onClick={() => setQuestion("Preciso fazer algo agora?")}>Preciso fazer algo agora?</button>
            {processo && <button onClick={() => setQuestion("Em que fase está meu processo?")}>Em que fase está meu processo?</button>}
          </div>
          <form className="chat-form" onSubmit={ask}>
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Pergunte sobre o seu processo..."
              aria-label="Pergunte sobre o seu processo"
              rows={3}
            />
            <div className="compose-actions">
              <span><Icon name="shield" size={14} /> Não informe dados pessoais</span>
              <button aria-label="Enviar pergunta" disabled={!question.trim() || asking}><Icon name="send" size={18} /></button>
            </div>
          </form>
          <p className="ai-note">A IA pode cometer erros. Confira as fontes antes de tomar decisões.</p>
        </div>
      </aside>
    </>
  )
}

function Header({
  openUpload,
  openChat,
  openMenu,
  processo,
  abrirProcesso,
  atividades,
  marcarLidas,
  ir,
}: {
  openUpload: () => void
  openChat: () => void
  openMenu: () => void
  processo: Processo | null
  abrirProcesso: () => void
  atividades: Atividade[]
  marcarLidas: () => void
  ir: (pagina: string) => void
}) {
  const [aberto, setAberto] = useState(false)
  const naoLidas = atividades.filter((a) => !a.lida).length
  return (
    <header className="topbar">
      <button className="icon-button menu-button" onClick={openMenu} aria-label="Abrir menu">
        <Icon name="menu" />
      </button>
      <div className="context">
        <span>Processo consultado</span>
        <button onClick={abrirProcesso}>
          {processo?.numero ?? "Consultar um processo"} <Icon name="chevron" size={14} />
        </button>
      </div>
      <div className="top-actions">
        <button className="secondary-button upload-top" onClick={openUpload}>
          <Icon name="upload" size={18} /> Enviar documento
        </button>
        <div className="relative">
          <button
            className="icon-button notification"
            aria-label={naoLidas ? `Notificações: ${naoLidas} não lidas` : "Notificações"}
            aria-expanded={aberto}
            onClick={() => {
              if (aberto) marcarLidas()
              setAberto(!aberto)
            }}
          >
            <Icon name="bell" size={20} />
            {naoLidas > 0 && <span />}
          </button>
          {aberto && (
            <div className="notification-panel">
              {atividades.length === 0 && <p>Nada por enquanto.</p>}
              {atividades.slice(0, 6).map((a) => (
                <button key={a.id} className={a.lida ? "" : "nova"} onClick={() => { marcarLidas(); setAberto(false); ir(a.pagina) }}>
                  <strong>{a.titulo}</strong>
                  <span>{a.detalhe} · {a.quando.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</span>
                </button>
              ))}
            </div>
          )}
        </div>
        <button className="chat-mobile-button" onClick={openChat}>
          <Icon name="spark" size={17} /> <span>Assistente</span>
        </button>
      </div>
    </header>
  )
}

function Help() {
  return (
    <main className="content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">USO RESPONSÁVEL</p>
          <h1>Ajuda e segurança</h1>
          <p className="intro">
            Entenda como protegemos seus dados e os limites das explicações
            geradas.
          </p>
        </div>
      </div>
      <div className="help-grid">
        <section className="help-feature">
          <div>
            <Icon name="shield" size={26} />
          </div>
          <h2>Privacidade desde o início</h2>
          <p>
            O arquivo original é apagado depois da análise. Os trechos usados
            para responder perguntas têm dados pessoais mascarados e expiram em
            cerca de uma hora. Este protótipo ainda não tem contas nem controle
            de acesso.
          </p>
        </section>
        <section className="help-feature">
          <div>
            <Icon name="quote" size={26} />
          </div>
          <h2>Respostas com fontes</h2>
          <p>
            Cada explicação aponta os documentos e trechos que serviram de base.
            Assim, você pode conferir a informação original.
          </p>
        </section>
        <section className="help-feature">
          <div>
            <Icon name="spark" size={26} />
          </div>
          <h2>IA com limites claros</h2>
          <p>
            O LEXAI oferece informação jurídica acessível, mas não substitui
            a análise e a orientação individual de um profissional.
          </p>
        </section>
      </div>
      <section className="notice-box">
        <strong>
          Precisa tomar uma decisão ou existe um prazo em andamento?
        </strong>
        <p>
          Converse com sua advogada, seu sindicato ou busque assistência
          jurídica gratuita. A ferramenta não recomenda estratégias nem toma
          decisões por você.
        </p>
      </section>
    </main>
  )
}

function UploadModal({ close, sent, comConta }: { close: () => void; sent: (arquivo: File, tarefaId: string) => void; comConta: boolean }) {
  const [guardar, setGuardar] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [error, setError] = useState("")
  const mounted = useRef(true)
  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])
  async function enviar(obter: () => Promise<File>) {
    setAnalyzing(true)
    setError("")
    try {
      const arquivo = await obter()
      if (arquivo.size > TAMANHO_MAXIMO) throw new Error("Arquivo maior que 20 MB.")
      const tarefaId = await enviarDocumento(arquivo, comConta && guardar)
      if (mounted.current) sent(arquivo, tarefaId)
    } catch (e) {
      if (!mounted.current) return
      setError((e as Error).message)
      setAnalyzing(false)
    }
  }
  function analyze() {
    if (!file) inputRef.current?.click()
    else void enviar(async () => file)
  }
  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close()
      }}
    >
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="upload-title">
        <button className="modal-close" onClick={close} aria-label="Fechar">
          <Icon name="close" />
        </button>
        <div className="modal-icon">
          <Icon name="upload" size={27} />
        </div>
        <h2 id="upload-title">Envie um documento</h2>
        <p>Adicione um PDF ou uma foto do processo para receber a explicação.</p>
        <button
          className={`dropzone ${file ? "has-file" : ""}`}
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            setFile(e.dataTransfer.files[0] ?? null)
            setError("")
          }}
        >
          <Icon name={file ? "check" : "upload"} size={25} />
          <strong>{file?.name ?? "Escolha ou arraste um arquivo"}</strong>
          <span>{file ? "Pronto para analisar" : "PDF, PNG, JPG ou WebP · máximo 20 MB"}</span>
        </button>
        <input
          ref={inputRef}
          className="hidden-input"
          type="file"
          accept="application/pdf,image/jpeg,image/png,image/webp"
          onChange={(e) => { setFile(e.target.files?.[0] ?? null); setError("") }}
        />
        <div className="modal-security">
          <Icon name="shield" size={17} /> {comConta && guardar ? "O original fica guardado, cifrado, na sua conta, com prazo para exclusão." : "O arquivo original é apagado depois da análise."}
        </div>
        {comConta && (
          <label className="my-3 flex items-start gap-3 text-left text-sm leading-6">
            <input type="checkbox" checked={guardar} onChange={(e) => setGuardar(e.target.checked)} className="mt-1 h-5 w-5" />
            Autorizo guardar o documento original na minha conta (opcional).
          </label>
        )}
        {error && <p className="modal-error" role="alert">{error}</p>}
        <button className="primary-button full" onClick={analyze} disabled={analyzing}>
          {analyzing ? "Enviando..." : "Continuar para análise"} {!analyzing && <Icon name="arrow" size={18} />}
        </button>
        <button className="link-example" disabled={analyzing} onClick={() => void enviar(documentoDeExemplo)}>
          Não tem um documento? Analisar um exemplo fictício
        </button>
      </div>
    </div>
  )
}

function Brand() {
  return <div className="brand"><div className="brand-mark"><span>L</span></div><div><strong>LEXAI</strong><small className="!text-sm !text-[#52665d]">Direito de entender</small></div></div>
}

const features: { icon: IconName; title: string; text: string }[] = [
  { icon: "file", title: "Decisões mais claras", text: "Envie uma decisão e receba a explicação em linguagem simples, com indicação das fontes." },
  { icon: "case", title: "Cada etapa, sem mistério", text: "Consulte as movimentações de um processo trabalhista pelo número." },
  { icon: "book", title: "Menos juridiquês", text: "Consulte termos jurídicos e encontre explicações diretas para as suas dúvidas." },
]

function PublicPage({ login, navigate, enter, signedIn }: { login: boolean; navigate: (page: string) => void; enter: (usuario: Usuario) => void; signedIn: boolean }) {
  return (
    <div className="min-h-screen bg-[#f3f5f2] text-[#172923]">
      <header className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 border-b border-[#dce4df] px-6 py-5">
        <Brand />
        <nav aria-label="Navegação de apresentação" className="flex flex-wrap gap-2">
          <button className={`min-h-11 rounded-lg px-4 text-sm font-semibold ${!login ? "bg-[#e1ece6]" : ""}`} aria-current={!login ? "page" : undefined} onClick={() => navigate("principal")}>Página principal</button>
          <button className="min-h-11 rounded-lg bg-[#153f36] px-5 text-sm font-semibold text-white" aria-current={login ? "page" : undefined} onClick={() => navigate(signedIn ? "inicio" : "login")}>{signedIn ? "Acessar painel" : "Login"}</button>
        </nav>
      </header>
      {login ? (
        <Login aoEntrar={enter} />
      ) : (
        <main className="mx-auto max-w-6xl px-6 py-12 md:py-20">
          <section className="grid items-center gap-10 md:grid-cols-[1.2fr_1fr]">
            <div><span className="text-sm font-semibold tracking-widest text-[#276b58]">INTELIGÊNCIA ARTIFICIAL • DIREITO DO TRABALHO</span><h1 className="mt-5 max-w-xl text-4xl font-bold leading-tight tracking-tight sm:text-5xl">Seu processo, em palavras que fazem sentido.</h1><p className="mt-6 max-w-lg text-base leading-7 text-[#52665d]">O LEXAI ajuda trabalhadores a compreender decisões, termos jurídicos e etapas de processos trabalhistas. Informação acessível para acompanhar o que importa.</p><button className="mt-8 inline-flex min-h-12 items-center gap-3 rounded-lg bg-[#153f36] px-6 text-base font-semibold text-white" onClick={() => navigate(signedIn ? "inicio" : "login")}>{signedIn ? "Voltar ao meu painel" : "Conhecer a demonstração"}<Icon name="arrow" /></button><p className="mt-4 text-sm text-[#52665d]">Protótipo acadêmico. A consulta de processo usa a base pública do DataJud (CNJ).</p></div>
            <div className="rounded-3xl bg-[#153f36] p-8 text-white sm:p-10">
              <div className="mb-8 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#e6bd77] text-[#153f36]"><Icon name="spark" size={28} /></div>
              <h2 className="text-2xl font-semibold">Entender é o primeiro passo.</h2>
              <ol className="mt-7 grid gap-6">{["Conheça as informações do seu processo", "Entenda a decisão em linguagem simples", "Confira as fontes e converse com um profissional"].map((text, i) => <li key={text} className="flex items-start gap-4 text-base leading-6"><span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#8eb7a7] text-sm text-[#f2d39d]">{i + 1}</span>{text}</li>)}</ol>
            </div>
          </section>
          <section className="mt-16" aria-labelledby="features-title"><h2 id="features-title" className="text-2xl font-bold">Como o LEXAI pode ajudar</h2><div className="mt-6 grid gap-5 md:grid-cols-3">{features.map((feature) => <article key={feature.title} className="rounded-xl border border-[#dce4df] bg-white p-6"><div className="mb-5 flex h-11 w-11 items-center justify-center rounded-xl bg-[#e1eee7] text-[#23634f]"><Icon name={feature.icon} /></div><h3 className="text-lg font-semibold">{feature.title}</h3><p className="mt-3 text-sm leading-6 text-[#52665d]">{feature.text}</p></article>)}</div></section>
          <aside className="mt-8 rounded-xl border border-[#e0cba5] bg-[#fff8e9] p-5 text-sm leading-6 text-[#65502f]"><strong>Informação, não aconselhamento jurídico.</strong> A IA pode cometer erros. O LEXAI não substitui uma advogada, um advogado ou assistência jurídica. Confirme prazos e decisões com um profissional.</aside>
        </main>
      )}
      <footer className="!text-sm !text-[#52665d]"><span>LEXAI · Informação jurídica em linguagem simples</span><span>Protótipo acadêmico · Acesso demonstrativo</span></footer>
    </div>
  )
}

function Profile({ usuario, logout }: { usuario: Usuario; logout: () => void }) {
  const conta = usuario.perfil === "conta"
  const [confirmando, setConfirmando] = useState(false)
  const [apagando, setApagando] = useState(false)
  const [erro, setErro] = useState("")
  const dados = [
    ["E-mail", usuario.email],
    ["Tipo de acesso", conta ? "Conta" : "Demonstração, sem conta"],
    ["Sessão", "Vale enquanto a página está aberta"],
  ]
  async function apagar() {
    setApagando(true)
    setErro("")
    try {
      await apagarMeusDados()
      logout()
    } catch (e) {
      setErro((e as Error).message)
      setApagando(false)
    }
  }
  return <main className="content">
    <div className="page-heading"><div><p className="eyebrow !text-sm">MINHA SESSÃO</p><h1>Meu perfil</h1><p className="intro !text-sm">Confira os dados do seu acesso.</p></div></div>
    <section className="max-w-2xl rounded-xl border border-[#dce4df] bg-white p-6 sm:p-8">
      <div className="flex items-center gap-4"><div className="flex h-16 w-16 items-center justify-center rounded-full bg-[#e6bd77] text-xl font-bold text-[#24463d]">{iniciais(usuario.nome)}</div><div><h2 className="text-xl font-bold">{usuario.nome}</h2><p className="mt-1 text-sm text-[#52665d]">{conta ? "Sua conta" : "Perfil fictício para demonstração"}</p></div></div>
      <dl className="mt-7 grid gap-5 border-t border-[#dce4df] pt-6">{dados.map(([label, value]) => <div key={label}><dt className="text-sm font-semibold text-[#52665d]">{label}</dt><dd className="mt-1 break-words text-base">{value}</dd></div>)}</dl>
      <div className="mt-7 rounded-lg bg-[#f1f6f3] p-4 text-sm leading-6 text-[#52665d]">{conta ? "Só você acessa as suas tarefas. O documento original só é guardado se você autorizar no envio." : "Sem conta, o documento é apagado depois da análise e os trechos expiram com a sessão."}</div>
      {conta && (
        <div className="mt-7 border-t border-[#dce4df] pt-6">
          <h2 className="text-lg font-semibold">Apagar meus dados</h2>
          <p className="mt-2 text-sm leading-6 text-[#52665d]">Remove a conta, os documentos guardados, os trechos, as respostas e os registros de consentimento. Não dá para desfazer.</p>
          {confirmando ? (
            <div className="mt-4 flex flex-wrap gap-3">
              <button className="min-h-11 rounded-lg bg-[#96362e] px-5 text-sm font-semibold text-white disabled:opacity-70" disabled={apagando} onClick={() => void apagar()}>{apagando ? "Apagando..." : "Sim, apagar tudo"}</button>
              <button className="min-h-11 rounded-lg border border-[#b8c9bf] px-5 text-sm font-semibold" disabled={apagando} onClick={() => setConfirmando(false)}>Cancelar</button>
            </div>
          ) : (
            <button className="mt-4 min-h-11 rounded-lg border border-[#a43c32] px-5 text-sm font-semibold text-[#96362e]" onClick={() => setConfirmando(true)}>Apagar meus dados</button>
          )}
          {erro && <p role="alert" className="mt-3 text-sm text-[#96362e]">{erro}</p>}
        </div>
      )}
      <button className="mt-6 min-h-11 rounded-lg border border-[#a43c32] px-5 text-sm font-semibold text-[#96362e]" onClick={logout}>{conta ? "Sair da conta" : "Sair da demonstração"}</button>
    </section>
  </main>
}

export default function App() {
  const [active, setActive] = useState("principal")
  const [usuario, setUsuario] = useState<Usuario | null>(null)
  const [session, setSession] = useState(0)
  useEffect(() => { document.title = "LEXAI · Entenda seu processo" }, [])
  const [uploadOpen, setUploadOpen] = useState(false)
  const [chatOpen, setChatOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [documentos, setDocumentos] = useState<DocumentoEnviado[]>([])
  const [contexto, setContexto] = useState<string | null>(null)
  const [processo, setProcesso] = useState<Processo | null>(null)
  const [atividades, setAtividades] = useState<Atividade[]>([])
  const [pendente, setPendente] = useState<PerguntaPendente | null>(null)
  const contador = useRef(0)
  const conexoes = useRef(new Map<string, () => void>())
  const encerrarConexoes = () => {
    conexoes.current.forEach((parar) => parar())
    conexoes.current.clear()
  }
  useEffect(() => encerrarConexoes, [])

  function registrar(titulo: string, detalhe: string, pagina: string) {
    const id = ++contador.current
    setAtividades((old) => [{ id, titulo, detalhe, pagina, quando: new Date(), lida: false }, ...old])
  }
  const [viuGlossario, setViuGlossario] = useState(false)
  const [perguntou, setPerguntou] = useState(false)
  useEffect(() => { if (active === "glossario") setViuGlossario(true) }, [active])
  async function carregarExemplo(destino = "processo") {
    try {
      const arquivo = await documentoDeExemplo()
      followDocument(arquivo, await enviarDocumento(arquivo, false), destino)
    } catch (e) {
      registrar("Não consegui carregar o exemplo", (e as Error).message, "documentos")
    }
  }
  function followDocument(arquivo: File, tarefaId: string, destino = "documentos") {
    setDocumentos((old) => [{ tarefaId, nome: arquivo.name, arquivo, enviadoEm: new Date(), eventos: [] }, ...old])
    setContexto(tarefaId)
    setUploadOpen(false)
    setActive(destino)
    registrar("Documento enviado", arquivo.name, "documentos")
    conexoes.current.set(tarefaId, acompanhar(tarefaId, (event: Evento) => {
      setDocumentos((old) => old.map((d) => (d.tarefaId === tarefaId ? { ...d, eventos: [...d.eventos, event] } : d)))
      if (event.tipo === "concluido") registrar("Análise concluída", arquivo.name, "documentos")
      if (event.tipo === "erro") registrar("A análise falhou", arquivo.name, "documentos")
    }))
  }
  function remover(tarefaId: string) {
    conexoes.current.get(tarefaId)?.()
    conexoes.current.delete(tarefaId)
    setDocumentos((old) => old.filter((d) => d.tarefaId !== tarefaId))
    if (contexto === tarefaId) setContexto(null)
  }
  function perguntar(texto: string, documentoId: string | null = null) {
    setContexto(documentoId)
    setPendente({ id: ++contador.current, texto, documentoId })
    setChatOpen(true)
  }
  function processoConsultado(novo: Processo) {
    setProcesso(novo)
    registrar("Processo consultado", `${novo.numero}${novo.encontrado ? "" : " (nada encontrado)"}`, "processo")
  }
  function logout() {
    encerrarConexoes()
    void sair()
    setDocumentos([])
    setContexto(null)
    setProcesso(null)
    setAtividades([])
    setPendente(null)
    setViuGlossario(false)
    setPerguntou(false)
    setUsuario(null)
    setSession((value) => value + 1)
    setUploadOpen(false)
    setChatOpen(false)
    setMenuOpen(false)
    setActive("principal")
  }
  if (active === "principal" || active === "login" || !usuario) {
    return <PublicPage key={active} login={active === "login"} navigate={setActive} signedIn={Boolean(usuario)} enter={(value) => { setUsuario(value); setActive("inicio"); if (value.perfil === "demonstracao" && !documentos.length) void carregarExemplo("inicio") }} />
  }
  const openUpload = () => setUploadOpen(true)
  const content =
    active === "perfil" ? (
      <Profile usuario={usuario} logout={logout} />
    ) : active === "documentos" ? (
      <Documentos documentos={documentos} openUpload={openUpload} perguntar={perguntar} remover={remover} />
    ) : active === "glossario" ? (
      <Glossario perguntar={perguntar} />
    ) : active === "ajuda" ? (
      <Help />
    ) : active === "processo" ? (
      <MeuProcesso comConta={usuario.perfil === "conta"} termosPendentes={Boolean(usuario.termosPendentes)}
        termosAceitos={() => setUsuario({ ...usuario, termosPendentes: false })} processo={processo} documentos={documentos} consultado={processoConsultado} perguntar={perguntar}
        openUpload={openUpload} carregarExemplo={() => void carregarExemplo()} ir={setActive} />
    ) : (
      <Inicio nome={usuario.nome} processo={processo} documentos={documentos} atividades={atividades} ir={setActive}
        openUpload={openUpload} carregarExemplo={() => void carregarExemplo()}
        conhecidos={[
          { rotulo: "Consultar um processo ou enviar um documento", feito: Boolean(processo) || documentos.length > 0 },
          { rotulo: "Ler a explicação de uma decisão", feito: documentos.some(temFrases) },
          { rotulo: "Fazer uma pergunta ao assistente", feito: perguntou },
          { rotulo: "Visitar o glossário", feito: viuGlossario },
        ]} />
    )
  return (
    <div className="app-shell" key={session}>
      <NavigationSidebar active={active} setActive={setActive} mobileOpen={menuOpen} close={() => setMenuOpen(false)} usuario={usuario} />
      <ChatSidebar
        mobileOpen={chatOpen}
        close={() => setChatOpen(false)}
        documentos={documentos}
        contexto={contexto}
        mudarContexto={setContexto}
        pendente={pendente}
        atendida={() => setPendente(null)}
        nome={usuario.nome}
        perguntou={() => setPerguntou(true)}
        processo={processo}
      />
      <div className="app-main">
        <Header
          openUpload={openUpload}
          openChat={() => setChatOpen(true)}
          openMenu={() => setMenuOpen(true)}
          processo={processo}
          abrirProcesso={() => setActive("processo")}
          atividades={atividades}
          marcarLidas={() => setAtividades((old) => old.map((a) => ({ ...a, lida: true })))}
          ir={setActive}
        />
        {content}
        <footer>
          <span>LEXAI · Informação jurídica em linguagem simples</span>
          <span role="note">{AVISO}</span>
        </footer>
      </div>
      {uploadOpen && <UploadModal close={() => setUploadOpen(false)} sent={followDocument} comConta={usuario.perfil === "conta"} />}
    </div>
  )
}
