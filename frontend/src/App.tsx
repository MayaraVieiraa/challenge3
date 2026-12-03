import { useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import {
  acompanharSSE,
  agruparFontes,
  apagarDadosConta,
  autenticar,
  carregarChecklists,
  carregarFases,
  enviarDocumentoApi,
  enviarPerguntaApi,
  limparMarkdown,
  sairSessao,
  traduzirEtapa,
  type ChecklistItem,
  type DocumentoSessao,
  type FaseCatalogo,
  type FonteAgrupada,
} from "./api";

type IconName =
  | "home"
  | "case"
  | "file"
  | "book"
  | "help"
  | "upload"
  | "bell"
  | "shield"
  | "check"
  | "clock"
  | "arrow"
  | "spark"
  | "send"
  | "quote"
  | "close"
  | "menu"
  | "search"
  | "download"
  | "chevron"
  | "star";

const paths: Record<IconName, ReactNode> = {
  home: (
    <>
      <path d="M3 11.5 12 4l9 7.5" />
      <path d="M5.5 10v10h13V10M9 20v-6h6v6" />
    </>
  ),
  case: (
    <>
      <path d="M4 8h16v11H4zM9 8V5h6v3" />
      <path d="M4 12h16M10 12v2h4v-2" />
    </>
  ),
  file: (
    <>
      <path d="M6 3h8l4 4v14H6zM14 3v5h4" />
      <path d="M9 13h6M9 17h6" />
    </>
  ),
  book: (
    <>
      <path d="M4 5.5A3.5 3.5 0 0 1 7.5 2H11v18H7.5A3.5 3.5 0 0 0 4 23.5z" />
      <path d="M20 5.5A3.5 3.5 0 0 0 16.5 2H13v18h3.5a3.5 3.5 0 0 1 3.5 3.5z" />
    </>
  ),
  help: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M9.8 9a2.3 2.3 0 1 1 3.4 2c-.8.5-1.2 1-1.2 2M12 17h.01" />
    </>
  ),
  upload: (
    <>
      <path d="M12 16V4M7 9l5-5 5 5" />
      <path d="M5 14v6h14v-6" />
    </>
  ),
  bell: (
    <>
      <path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 8h18c0-1-3-1-3-8M10 21h4" />
    </>
  ),
  shield: (
    <>
      <path d="M12 3 4.5 6v5.5c0 4.8 3.2 8 7.5 9.5 4.3-1.5 7.5-4.7 7.5-9.5V6z" />
      <path d="m9 12 2 2 4-4" />
    </>
  ),
  check: <path d="m5 12 4.2 4L19 6.5" />,
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3.5 2" />
    </>
  ),
  arrow: (
    <>
      <path d="M5 12h14M14 7l5 5-5 5" />
    </>
  ),
  spark: (
    <>
      <path d="m12 3 1.4 4.1L17.5 8.5l-4.1 1.4L12 14l-1.4-4.1-4.1-1.4 4.1-1.4z" />
      <path d="m18.5 15 .7 2.3 2.3.7-2.3.7-.7 2.3-.7-2.3-2.3-.7 2.3-.7z" />
    </>
  ),
  send: (
    <>
      <path d="m4 4 17 8-17 8 3-8zM7 12h14" />
    </>
  ),
  quote: (
    <>
      <path d="M7 10h4v6H5v-4c0-3 1.5-5 4-6M17 10h4v6h-6v-4c0-3 1.5-5 4-6" />
    </>
  ),
  close: (
    <>
      <path d="m6 6 12 12M18 6 6 18" />
    </>
  ),
  menu: (
    <>
      <path d="M4 7h16M4 12h16M4 17h16" />
    </>
  ),
  search: (
    <>
      <circle cx="11" cy="11" r="7" />
      <path d="m16 16 5 5" />
    </>
  ),
  download: (
    <>
      <path d="M12 4v11M8 11l4 4 4-4" />
      <path d="M5 19h14" />
    </>
  ),
  chevron: <path d="m9 6 6 6-6 6" />,
  star: <path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9z" />,
};

function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name]}
    </svg>
  );
}

const navItems: { id: string; label: string }[] = [
  { id: "inicio", label: "Início" },
  { id: "processo", label: "Meu processo" },
  { id: "documentos", label: "Documentos" },
  { id: "glossario", label: "Glossário jurídico" },
  { id: "ajuda", label: "Ajuda e segurança" },
];

type ChatMsg = {
  id: string;
  by: "user" | "ai";
  text: string;
  etapa?: string;
  loading?: boolean;
  avisos?: string[];
  fontes?: FonteAgrupada[];
};

function iniciaisPerfil(email: string, visitante: boolean): string {
  if (visitante || !email) return "VS";
  const parte = email.split("@")[0].replace(/[^a-zA-Z0-9]/g, "");
  return (parte.slice(0, 2) || "LX").toUpperCase();
}

function nomePerfil(email: string, visitante: boolean): string {
  if (visitante || !email) return "Visitante";
  return email;
}

function NavigationSidebar({
  active,
  setActive,
  mobileOpen,
  close,
  email,
  visitante,
}: {
  active: string;
  setActive: (id: string) => void;
  mobileOpen: boolean;
  close: () => void;
  email: string;
  visitante: boolean;
}) {
  const nome = nomePerfil(email, visitante);
  const iniciais = iniciaisPerfil(email, visitante);
  return (
    <>
      <div className={`menu-overlay ${mobileOpen ? "visible" : ""}`} onClick={close} />
      <aside className={`nav-sidebar ${mobileOpen ? "open" : ""}`}>
        <div className="nav-brand-row">
          <div className="brand">
            <div className="brand-mark">
              <span>L</span>
            </div>
            <div>
              <strong>LEXAI</strong>
              <small>Entenda seu processo</small>
            </div>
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
                setActive(item.id);
                close();
              }}
            >
              <span>{item.label}</span>
              {active === item.id && <i />}
            </button>
          ))}
        </nav>
        <div className="nav-security">
          <Icon name="shield" size={17} />
          <div>
            <strong>Ambiente seguro</strong>
            <span>Dados protegidos pela LGPD</span>
          </div>
        </div>
        <button
          className="nav-profile min-h-11 w-full border-0 bg-white text-left"
          onClick={() => {
            setActive("perfil");
            close();
          }}
          aria-label={`${nome} — abrir meu perfil`}
          aria-current={active === "perfil" ? "page" : undefined}
        >
          <div className="avatar">{iniciais}</div>
          <div>
            <strong>{nome}</strong>
            <span>{visitante ? "Modo visitante" : "Conta autenticada"}</span>
          </div>
          <Icon name="chevron" size={15} />
        </button>
      </aside>
    </>
  );
}

function ChatSidebar({
  mobileOpen,
  close,
  token,
  docAtual,
  perguntaExterna,
  consumirPerguntaExterna,
}: {
  mobileOpen: boolean;
  close: () => void;
  token: string;
  docAtual: DocumentoSessao | null;
  perguntaExterna: string | null;
  consumirPerguntaExterna: () => void;
}) {
  const [question, setQuestion] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [fontesAbertas, setFontesAbertas] = useState<Record<string, boolean>>({});
  const canceladorRef = useRef<(() => void) | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      id: "boas-vindas",
      by: "ai",
      text: "Olá! Posso responder dúvidas sobre Direito do Trabalho brasileiro e explicar trechos do documento enviado com base nas fontes verificadas.",
    },
  ]);

  useEffect(() => {
    return () => {
      canceladorRef.current?.();
    };
  }, []);

  useEffect(() => {
    if (perguntaExterna) {
      setQuestion(perguntaExterna);
      consumirPerguntaExterna();
    }
  }, [perguntaExterna, consumirPerguntaExterna]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function enviarPerguntaTexto(textoPergunta: string) {
    const limpa = textoPergunta.trim();
    if (!limpa || enviando) return;
    setQuestion("");
    setEnviando(true);
    canceladorRef.current?.();

    const aiId = `ai-${Date.now()}`;
    setMessages((old) => [
      ...old,
      { id: `u-${Date.now()}`, by: "user", text: limpa },
      { id: aiId, by: "ai", text: "", etapa: traduzirEtapa("na_fila"), loading: true, fontes: [], avisos: [] },
    ]);

    try {
      const { tarefa_id } = await enviarPerguntaApi(limpa, token, docAtual?.id ?? null);
      const frasesColetadas: Extract<import("./eventos").Evento, { tipo: "frase" }>[] = [];

      canceladorRef.current = acompanharSSE(tarefa_id, token, {
        onEvento: (ev) => {
          if (ev.tipo === "status") {
            setMessages((old) =>
              old.map((m) => (m.id === aiId ? { ...m, etapa: traduzirEtapa(ev.etapa) } : m)),
            );
          } else if (ev.tipo === "frase") {
            frasesColetadas.push(ev);
            const textoUnido = frasesColetadas.map((f) => limparMarkdown(f.texto)).join(" ");
            const agrupadas = agruparFontes(frasesColetadas);
            setMessages((old) =>
              old.map((m) =>
                m.id === aiId ? { ...m, text: textoUnido, fontes: agrupadas } : m,
              ),
            );
          } else if (ev.tipo === "aviso") {
            setMessages((old) =>
              old.map((m) =>
                m.id === aiId ? { ...m, avisos: [...(m.avisos ?? []), limparMarkdown(ev.texto)] } : m,
              ),
            );
          } else if (ev.tipo === "erro") {
            setMessages((old) =>
              old.map((m) =>
                m.id === aiId
                  ? { ...m, loading: false, etapa: undefined, text: m.text || ev.mensagem }
                  : m,
              ),
            );
            setEnviando(false);
          } else if (ev.tipo === "concluido") {
            setMessages((old) =>
              old.map((m) =>
                m.id === aiId
                  ? {
                      ...m,
                      loading: false,
                      etapa: undefined,
                      text:
                        m.text ||
                        m.avisos?.[0] ||
                        "Não foi possível gerar uma explicação apoiada diretamente nas fontes.",
                    }
                  : m,
              ),
            );
            setEnviando(false);
          }
        },
        onErro: (msg) => {
          setMessages((old) =>
            old.map((m) => (m.id === aiId ? { ...m, loading: false, etapa: undefined, text: msg } : m)),
          );
          setEnviando(false);
        },
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Falha ao enviar a pergunta.";
      setMessages((old) =>
        old.map((m) => (m.id === aiId ? { ...m, loading: false, etapa: undefined, text: msg } : m)),
      );
      setEnviando(false);
    }
  }

  function ask(e: FormEvent) {
    e.preventDefault();
    void enviarPerguntaTexto(question);
  }

  return (
    <>
      <div className={`mobile-overlay ${mobileOpen ? "visible" : ""}`} onClick={close} />
      <aside className={`chat-sidebar ${mobileOpen ? "open" : ""}`}>
        <div className="chat-panel-top">
          <div>
            <span>ASSISTENTE IA</span>
            <strong>Converse sobre seus direitos</strong>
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
            <h2>Assistente LEXAI</h2>
            <span>
              <i /> {docAtual ? "Com documento carregado" : "Base CLT e precedentes"}
            </span>
          </div>
          <button aria-label="Fontes verificadas por NLI" title="Cada frase exibida é conferida contra as fontes">
            <Icon name="help" size={17} />
          </button>
        </div>

        <div className="chat-context">
          <Icon name="case" size={16} />
          <div>
            <span>Contexto atual</span>
            <strong>{docAtual ? docAtual.nome : "Pergunta geral trabalhista"}</strong>
          </div>
        </div>

        <div className="sidebar-chat" aria-live="polite" ref={scrollRef}>
          <div className="day-divider">
            <span>Hoje</span>
          </div>
          {messages.map((message) => {
            const aberta = Boolean(fontesAbertas[message.id]);
            const fontes = message.fontes ?? [];
            return (
              <div key={message.id} className={`chat-entry ${message.by}`}>
                {message.by === "ai" && (
                  <div className="mini-assistant">
                    <Icon name="spark" size={13} />
                  </div>
                )}
                <div>
                  <div className="message">
                    {message.loading && message.etapa && !message.text && <span>{message.etapa}</span>}
                    {message.text && <span>{message.text}</span>}
                    {message.loading && message.text && (
                      <div style={{ marginTop: 6, fontSize: 9.5, color: "#2c705f" }}>{message.etapa}</div>
                    )}
                    {message.avisos && message.avisos.length > 0 && message.text !== message.avisos[0] && (
                      <div style={{ marginTop: 8, fontSize: 9.5, color: "#9a5e1a" }}>
                        {message.avisos.join(" ")}
                      </div>
                    )}
                  </div>
                  {fontes.length > 0 && (
                    <>
                      <button
                        type="button"
                        className="message-source"
                        aria-expanded={aberta}
                        onClick={() =>
                          setFontesAbertas((prev) => ({ ...prev, [message.id]: !prev[message.id] }))
                        }
                      >
                        <Icon name="quote" size={13} />{" "}
                        {aberta ? "Ocultar fontes citadas" : `Ver fontes citadas (${fontes.length})`}
                      </button>
                      {aberta && (
                        <div className="source-quotes-box">
                          {fontes.map((f) => (
                            <div key={f.id} className="source-quote-item">
                              <strong>{f.fonte}</strong>
                              <p>{f.trecho_texto}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        <div className="sidebar-compose">
          <p>PERGUNTAS SUGERIDAS</p>
          <div className="suggestions">
            <button
              type="button"
              onClick={() => setQuestion("Quem trabalha à noite tem direito a adicional? De quanto?")}
            >
              Adicional noturno
            </button>
            <button type="button" onClick={() => setQuestion("Como funciona o aviso prévio proporcional?")}>
              Aviso prévio
            </button>
          </div>
          <form className="chat-form" onSubmit={ask}>
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Pergunte sem informar CPF ou dados pessoais..."
              aria-label="Sua dúvida trabalhista"
              rows={3}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void enviarPerguntaTexto(question);
                }
              }}
            />
            <div className="compose-actions">
              <span>
                <Icon name="shield" size={14} /> Conversa protegida
              </span>
              <button type="submit" aria-label="Enviar pergunta" disabled={!question.trim() || enviando}>
                <Icon name="send" size={18} />
              </button>
            </div>
          </form>
          <p className="ai-note">Não substitui advogado, Defensoria Pública ou setor de atermação.</p>
        </div>
      </aside>
    </>
  );
}

function Header({
  openUpload,
  openChat,
  openMenu,
  docAtual,
}: {
  openUpload: () => void;
  openChat: () => void;
  openMenu: () => void;
  docAtual: DocumentoSessao | null;
}) {
  return (
    <header className="topbar">
      <button className="icon-button menu-button" onClick={openMenu} aria-label="Abrir menu">
        <Icon name="menu" />
      </button>
      <div className="context">
        <span>Contexto atual</span>
        <button type="button" onClick={openUpload}>
          {docAtual ? docAtual.nome : "Nenhum documento enviado"} <Icon name="chevron" size={14} />
        </button>
      </div>
      <div className="top-actions">
        <button className="secondary-button upload-top" onClick={openUpload}>
          <Icon name="upload" size={18} /> Enviar documento
        </button>
        <button className="chat-mobile-button" onClick={openChat}>
          <Icon name="spark" size={17} /> <span>Assistente</span>
        </button>
      </div>
    </header>
  );
}

function Dashboard({
  openUpload,
  docAtual,
  fases,
  checklists,
}: {
  openUpload: () => void;
  docAtual: DocumentoSessao | null;
  fases: FaseCatalogo[];
  checklists: ChecklistItem[];
}) {
  const [tab, setTab] = useState<"resumo" | "fontes" | "checklists">("resumo");
  const fontesAgrupadas = useMemo(() => agruparFontes(docAtual?.frases ?? []), [docAtual?.frases]);

  const stages = useMemo(
    () => [
      {
        label: "Envio do arquivo",
        date: docAtual ? docAtual.enviadoEm : "Aguardando",
        state: docAtual ? "done" : "current",
      },
      {
        label: "Leitura (PDF/OCR)",
        date: docAtual
          ? docAtual.etapaAtual === "lendo" || docAtual.etapaAtual === "na_fila"
            ? "Em andamento"
            : "Concluída"
          : "Pendente",
        state: !docAtual
          ? "next"
          : docAtual.etapaAtual === "lendo" || docAtual.etapaAtual === "na_fila"
            ? "current"
            : "done",
      },
      {
        label: "Explicação e NLI",
        date: docAtual
          ? docAtual.processando
            ? traduzirEtapa(docAtual.etapaAtual)
            : "Concluída"
          : "Pendente",
        state: !docAtual
          ? "next"
          : docAtual.processando && docAtual.etapaAtual !== "lendo" && docAtual.etapaAtual !== "na_fila"
            ? "current"
            : docAtual.processando
              ? "next"
              : "done",
      },
      {
        label: "Conferência humana",
        date: "Com advogado / Defensoria",
        state: docAtual && !docAtual.processando ? "current" : "next",
      },
    ],
    [docAtual],
  );

  return (
    <main className="content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">{docAtual ? `DOCUMENTO: ${docAtual.nome.toUpperCase()}` : "ANÁLISE DE DOCUMENTO"}</p>
          <h1>Meu processo</h1>
          <p className="intro">Acompanhe a explicação verificada, as fontes literais e possíveis próximos passos.</p>
        </div>
        <div className="updated">
          <span className="pulse" />{" "}
          {docAtual?.processando ? traduzirEtapa(docAtual.etapaAtual) : docAtual ? `Enviado às ${docAtual.enviadoEm}` : "Pronto para análise"}
        </div>
      </div>

      <section className="status-card">
        <div className="status-main">
          <span className="section-label">ESTADO DA ANÁLISE</span>
          <div className="status-title">
            <div className="status-symbol">
              <Icon name="case" size={24} />
            </div>
            <div>
              <h2>
                {!docAtual
                  ? "Nenhum documento analisado ainda"
                  : docAtual.processando
                    ? "Analisando seu documento..."
                    : docAtual.erro
                      ? "Falha ao analisar"
                      : "Análise concluída"}
              </h2>
              <p>
                {!docAtual
                  ? "Envie um PDF ou foto do documento trabalhista para começar."
                  : docAtual.processando
                    ? traduzirEtapa(docAtual.etapaAtual)
                    : `${docAtual.frases.length} frase(s) verificada(s) e ${fontesAgrupadas.length} fonte(s) citada(s).`}
              </p>
            </div>
          </div>
        </div>
        <div className="status-detail">
          <span>Aviso importante</span>
          <p>
            O LEXAI explica o que o documento diz; não substitui advogado, Defensoria Pública ou o setor de
            atermação.
          </p>
        </div>
        <button className="link-button" onClick={openUpload}>
          {docAtual ? "Enviar outro arquivo" : "Enviar documento"} <Icon name="arrow" size={17} />
        </button>
      </section>

      <div className="dashboard-grid">
        <div className="main-column">
          <section className="card process-card">
            <div className="card-head">
              <div>
                <span className="section-label">FLUXO DE ANÁLISE</span>
                <h2>Etapas da verificação</h2>
              </div>
            </div>
            <div className="timeline">
              {stages.map((stage, index) => (
                <div className={`stage ${stage.state}`} key={stage.label}>
                  <div className="stage-track">
                    <div className="stage-dot">
                      {stage.state === "done" ? <Icon name="check" size={15} /> : index + 1}
                    </div>
                    {index < stages.length - 1 && <div className="line" />}
                  </div>
                  <div className="stage-copy">
                    <strong>{stage.label}</strong>
                    <span>{stage.date}</span>
                    {stage.state === "current" && <em>Etapa atual</em>}
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="card explanation-card">
            <div className="card-head">
              <div>
                <span className="section-label">ENTENDA O DOCUMENTO</span>
                <h2>Resumo em linguagem simples</h2>
              </div>
              <div className="confidence">
                <Icon name="shield" size={15} /> Verificação NLI ativa
              </div>
            </div>
            <div className="tabs" role="tablist">
              <button role="tab" aria-selected={tab === "resumo"} className={tab === "resumo" ? "selected" : ""} onClick={() => setTab("resumo")}>
                Resumo
              </button>
              <button role="tab" aria-selected={tab === "fontes"} className={tab === "fontes" ? "selected" : ""} onClick={() => setTab("fontes")}>
                Fontes citadas ({fontesAgrupadas.length})
              </button>
              <button role="tab" aria-selected={tab === "checklists"} className={tab === "checklists" ? "selected" : ""} onClick={() => setTab("checklists")}>
                Checklists de documentos (RF08)
              </button>
            </div>

            {tab === "resumo" && (
              <div className="tab-content" aria-live="polite" aria-busy={Boolean(docAtual?.processando)}>
                {!docAtual ? (
                  <p>
                    Nenhum documento foi enviado nesta sessão ainda. Use o botão <strong>Enviar documento</strong> para
                    analisar uma sentença, ata ou atestado.
                  </p>
                ) : (
                  <>
                    {docAtual.processando && (
                      <div className="live-status-pill">
                        <span className="pulse" /> {traduzirEtapa(docAtual.etapaAtual)}
                      </div>
                    )}
                    {docAtual.frases.length > 0 && (
                      <p>{docAtual.frases.map((f) => limparMarkdown(f.texto)).join(" ")}</p>
                    )}
                    {!docAtual.processando && docAtual.frases.length === 0 && !docAtual.erro && (
                      <p>Nenhuma frase atingiu suporte direto nas fontes. Confira os avisos ou envie um arquivo mais nítido.</p>
                    )}
                    {docAtual.avisos.map((aviso, idx) => (
                      <div key={idx} className="alert-banner warning">
                        {aviso}
                      </div>
                    ))}
                    {docAtual.erro && (
                      <div className="alert-banner error">
                        <strong>{docAtual.erro.mensagem}</strong> — {docAtual.erro.o_que_fazer}
                      </div>
                    )}
                  </>
                )}
              </div>
            )}

            {tab === "fontes" && (
              <div className="tab-content">
                {fontesAgrupadas.length === 0 ? (
                  <p>As fontes literais usadas para justificar cada afirmação aparecerão aqui, sem repetição.</p>
                ) : (
                  fontesAgrupadas.map((f) => (
                    <article key={f.id} className="literal-source-card">
                      <div className="literal-source-head">
                        <strong>{f.fonte}</strong>
                        <span>{f.ordens.length} citação(ões)</span>
                      </div>
                      <p>{f.trecho_texto}</p>
                    </article>
                  ))
                )}
              </div>
            )}

            {tab === "checklists" && (
              <div className="tab-content">
                {checklists.length === 0 ? (
                  <p>Carregando checklists do catálogo...</p>
                ) : (
                  checklists.map((c, idx) => (
                    <article key={c.id ?? idx} className="literal-source-card">
                      <div className="literal-source-head">
                        <strong>{c.titulo ?? c.fase ?? "Checklist"}</strong>
                      </div>
                      <ul style={{ margin: "6px 0 0 18px", padding: 0 }}>
                        {c.itens.map((it) => (
                          <li key={it}>{it}</li>
                        ))}
                      </ul>
                    </article>
                  ))
                )}
              </div>
            )}

            {fontesAgrupadas.length > 0 && (
              <div className="source-row">
                <div>
                  <Icon name="quote" size={17} />
                  <span>
                    Baseado em <strong>{fontesAgrupadas.map((f) => f.fonte).join(", ")}</strong>.
                  </span>
                </div>
                <button type="button" onClick={() => setTab("fontes")}>
                  Ver trechos literais
                </button>
              </div>
            )}
          </section>

          <section className="card next-card">
            <div className="card-head">
              <div>
                <span className="section-label">CATÁLOGO RF05 · POSSÍVEIS PRÓXIMOS PASSOS</span>
                <h2>O que pode acontecer em um processo trabalhista</h2>
              </div>
              <Icon name="clock" size={23} />
            </div>
            {fases.length === 0 ? (
              <div className="next-item">
                <div className="number">1</div>
                <div>
                  <strong>Consulte um profissional</strong>
                  <p>Confirme prazos, recursos e documentos necessários com advogado, sindicato ou Defensoria.</p>
                </div>
              </div>
            ) : (
              fases.map((fase, idx) => (
                <div className="next-item" key={fase.id}>
                  <div className="number">{idx + 1}</div>
                  <div>
                    <strong>{fase.titulo}</strong>
                    <p>{fase.resumo}</p>
                    {fase.proximos_passos_possiveis && fase.proximos_passos_possiveis.length > 0 && (
                      <p>Possíveis caminhos: {fase.proximos_passos_possiveis.join(" · ")}</p>
                    )}
                    {(fase.exige_advogado || fase.aviso_sumula_425) && (
                      <span className="warning">
                        {fase.aviso_sumula_425 ?? "Atenção: esta etapa costuma exigir advogado (Súmula 425 do TST)."}
                      </span>
                    )}
                  </div>
                </div>
              ))
            )}
          </section>
        </div>

        <aside className="right-column">
          <section className="document-card">
            <div className="doc-icon">
              <Icon name="file" size={21} />
            </div>
            <div>
              <span>DOCUMENTO MAIS RECENTE</span>
              <strong>{docAtual ? docAtual.nome : "Nenhum enviado"}</strong>
              <small>
                {docAtual
                  ? `${docAtual.guardar ? "Guardado (opt-in)" : "Descartado após leitura"} · ${docAtual.enviadoEm}`
                  : "PDF ou imagem até 20 MB"}
              </small>
            </div>
          </section>
          <button className="add-document" onClick={openUpload}>
            <Icon name="upload" size={19} /> {docAtual ? "Analisar outro documento" : "Enviar documento"}
          </button>
        </aside>
      </div>
    </main>
  );
}

function Home({
  email,
  visitante,
  docAtual,
  openProcess,
  openUpload,
  openGlossary,
}: {
  email: string;
  visitante: boolean;
  docAtual: DocumentoSessao | null;
  openProcess: () => void;
  openUpload: () => void;
  openGlossary: () => void;
}) {
  const saudacao = visitante || !email ? "Olá!" : `Olá, ${email.split("@")[0]}.`;
  const hoje = new Date().toLocaleDateString("pt-BR", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  return (
    <main className="content home-content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">{hoje.toUpperCase()}</p>
          <h1>{saudacao}</h1>
          <p className="intro">Envie um documento trabalhista ou tire dúvidas com o assistente ao lado.</p>
        </div>
        <div className="updated">
          <span className="pulse" /> Sistema pronto
        </div>
      </div>

      <section className="home-process-card">
        <div className="home-process-copy">
          <div className="home-process-icon">
            <Icon name="case" size={23} />
          </div>
          <div>
            <span>{docAtual ? "ÚLTIMO DOCUMENTO" : "COMECE POR AQUI"}</span>
            <h2>{docAtual ? docAtual.nome : "Analise seu documento com fontes"}</h2>
            <p>
              {docAtual
                ? docAtual.processando
                  ? traduzirEtapa(docAtual.etapaAtual)
                  : `${docAtual.frases.length} frase(s) verificada(s) disponíveis no painel do processo.`
                : "Envie PDF ou foto. Cada afirmação passa por verificação automática antes de aparecer na tela."}
            </p>
          </div>
        </div>
        <div className="home-process-action">
          <span>
            <i /> Protegido pela LGPD
          </span>
          <button onClick={docAtual ? openProcess : openUpload}>
            {docAtual ? "Ver análise" : "Enviar documento"} <Icon name="arrow" size={17} />
          </button>
        </div>
      </section>

      <div className="home-section-head">
        <span>ACESSOS RÁPIDOS</span>
        <h2>Como podemos ajudar?</h2>
      </div>
      <section className="quick-grid">
        <button onClick={openUpload}>
          <div className="quick-icon gold">
            <Icon name="upload" size={21} />
          </div>
          <div>
            <strong>Analisar documento</strong>
            <span>Envie um PDF ou foto do processo</span>
          </div>
          <Icon name="arrow" size={17} />
        </button>
        <button onClick={openProcess}>
          <div className="quick-icon green">
            <Icon name="spark" size={21} />
          </div>
          <div>
            <strong>Entender o resultado</strong>
            <span>Veja o resumo e os trechos literais</span>
          </div>
          <Icon name="arrow" size={17} />
        </button>
        <button onClick={openGlossary}>
          <div className="quick-icon blue">
            <Icon name="book" size={21} />
          </div>
          <div>
            <strong>Consultar glossário</strong>
            <span>Entenda termos sem juridiquês</span>
          </div>
          <Icon name="arrow" size={17} />
        </button>
      </section>
    </main>
  );
}

function Documents({
  docs,
  openUpload,
  selecionarDoc,
}: {
  docs: DocumentoSessao[];
  openUpload: () => void;
  selecionarDoc: (id: string) => void;
}) {
  const [busca, setBusca] = useState("");
  const filtrados = docs.filter((d) => d.nome.toLowerCase().includes(busca.trim().toLowerCase()));
  return (
    <main className="content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">ARQUIVOS DESTA SESSÃO</p>
          <h1>Seus documentos</h1>
          <p className="intro">Consulte os arquivos enviados nesta sessão e abra a explicação verificada.</p>
        </div>
        <button className="primary-button" onClick={openUpload}>
          <Icon name="upload" size={18} /> Enviar documento
        </button>
      </div>
      <div className="document-toolbar">
        <div className="search-box">
          <Icon name="search" size={18} />
          <input
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar documento"
            aria-label="Buscar documento"
          />
        </div>
        <span>{filtrados.length} documento(s)</span>
      </div>
      {filtrados.length === 0 ? (
        <section className="card">
          <p style={{ margin: 0, fontSize: 12, color: "#5f6e69" }}>
            {docs.length === 0
              ? "Nenhum documento enviado ainda. Clique em “Enviar documento” para começar."
              : "Nenhum documento corresponde à sua busca."}
          </p>
        </section>
      ) : (
        <section className="documents-list">
          {filtrados.map((doc) => (
            <button className="document-row" key={doc.id} onClick={() => selecionarDoc(doc.id)}>
              <div className="file-tile">
                <Icon name="file" />
              </div>
              <div className="document-name">
                <strong>{doc.nome}</strong>
                <span>{doc.guardar ? "Guardado (opt-in)" : "Descartado após leitura"}</span>
              </div>
              <span className="document-date">{doc.enviadoEm}</span>
              <span className="analyzed">
                <Icon name={doc.processando ? "clock" : "check"} size={14} />{" "}
                {doc.processando ? "Processando" : "Analisado"}
              </span>
              <Icon name="chevron" size={18} />
            </button>
          ))}
        </section>
      )}
    </main>
  );
}

function Glossary({ perguntarNoChat }: { perguntarNoChat: (termo: string) => void }) {
  const [busca, setBusca] = useState("");
  const terms = [
    ["Recurso ordinário", "Pedido para que o Tribunal reveja uma sentença dada pelo juiz de primeira instância."],
    ["Sentença", "Decisão do juiz que analisa os pedidos feitos no processo."],
    ["Dispositivo", "Parte final da decisão onde o juiz diz exatamente o que foi aceito ou negado."],
    ["Trânsito em julgado", "Momento em que não é mais possível apresentar recursos contra uma decisão."],
    ["Adicional noturno", "Acréscimo pago ao trabalhador urbano que atua entre 22h e 5h (Art. 73 da CLT)."],
    ["Aviso prévio", "Comunicação antecipada de encerramento do contrato de trabalho sem justa causa."],
    ["FGTS", "Depósito mensal feito pelo empregador em uma conta vinculada ao trabalhador."],
    ["Justiça gratuita", "Isenção de custas processuais para quem não pode pagar sem prejuízo do sustento."],
  ];
  const filtrados = terms.filter(
    ([n, d]) =>
      n.toLowerCase().includes(busca.trim().toLowerCase()) ||
      d.toLowerCase().includes(busca.trim().toLowerCase()),
  );
  return (
    <main className="content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">SEM JURIDIQUÊS</p>
          <h1>Glossário jurídico</h1>
          <p className="intro">Explicações diretas para termos comuns em processos trabalhistas.</p>
        </div>
      </div>
      <div className="glossary-search search-box">
        <Icon name="search" size={19} />
        <input
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
          placeholder="Busque um termo, como “sentença”"
          aria-label="Buscar termo no glossário"
        />
      </div>
      <section className="glossary-grid">
        {filtrados.map(([name, description]) => (
          <article className="term-card" key={name}>
            <span>{name.slice(0, 1)}</span>
            <div>
              <h2>{name}</h2>
              <p>{description}</p>
              <button type="button" onClick={() => perguntarNoChat(`O que significa ${name} na CLT?`)}>
                Perguntar ao assistente <Icon name="arrow" size={15} />
              </button>
            </div>
          </article>
        ))}
      </section>
    </main>
  );
}

function Help() {
  return (
    <main className="content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">USO RESPONSÁVEL</p>
          <h1>Ajuda e segurança</h1>
          <p className="intro">Entenda como protegemos seus dados e os limites das explicações geradas.</p>
        </div>
      </div>
      <div className="help-grid">
        <section className="help-feature">
          <div>
            <Icon name="shield" size={26} />
          </div>
          <h2>Privacidade e opt-in (LGPD)</h2>
          <p>
            Sem marcar a opção de guarda, o arquivo enviado é apagado logo após o processamento. Você pode apagar sua
            conta e dados a qualquer momento.
          </p>
        </section>
        <section className="help-feature">
          <div>
            <Icon name="quote" size={26} />
          </div>
          <h2>Respostas verificadas com fontes</h2>
          <p>
            Cada frase exibida passa por conferência automática (NLI) contra os artigos de lei, súmulas e trechos do
            documento citado.
          </p>
        </section>
        <section className="help-feature">
          <div>
            <Icon name="spark" size={26} />
          </div>
          <h2>IA com limites claros</h2>
          <p>
            O LEXAI oferece informação jurídica acessível, mas não substitui advogado, Defensoria Pública ou o setor de
            atermação.
          </p>
        </section>
      </div>
      <section className="notice-box">
        <strong>Precisa tomar uma decisão ou existe um prazo em andamento?</strong>
        <p>
          Converse com sua advogada, seu sindicato ou busque a Defensoria Pública. A ferramenta não recomenda
          estratégias nem toma decisões por você.
        </p>
      </section>
    </main>
  );
}

function UploadModal({
  close,
  autenticado,
  aoEnviar,
}: {
  close: () => void;
  autenticado: boolean;
  aoEnviar: (arquivo: File, guardar: boolean) => Promise<void>;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [guardar, setGuardar] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function analisar() {
    if (!arquivo) {
      inputRef.current?.click();
      return;
    }
    setErro(null);
    setEnviando(true);
    try {
      await aoEnviar(arquivo, autenticado && guardar);
      close();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Erro ao enviar documento.");
      setEnviando(false);
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !enviando) close();
      }}
    >
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="upload-title">
        <button className="modal-close" onClick={close} aria-label="Fechar" disabled={enviando}>
          <Icon name="close" />
        </button>
        <div className="modal-icon">
          <Icon name="upload" size={27} />
        </div>
        <h2 id="upload-title">Envie um documento</h2>
        <p>Adicione um PDF ou uma imagem do processo (ou foto da câmera).</p>
        <button
          type="button"
          className={`dropzone ${arquivo ? "has-file" : ""}`}
          onClick={() => inputRef.current?.click()}
        >
          <Icon name={arquivo ? "check" : "upload"} size={25} />
          <strong>{arquivo ? arquivo.name : "Escolha um arquivo"}</strong>
          <span>{arquivo ? "Pronto para enviar" : "PDF, PNG ou JPG · máximo 20 MB"}</span>
        </button>
        <input
          ref={inputRef}
          className="hidden-input"
          type="file"
          accept="application/pdf,image/*"
          capture="environment"
          onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
        />
        <label className={`optin-box ${!autenticado ? "disabled" : ""}`}>
          <input
            type="checkbox"
            checked={autenticado && guardar}
            disabled={!autenticado}
            onChange={(e) => setGuardar(e.target.checked)}
          />
          <span>
            {autenticado
              ? "Quero guardar este documento criptografado na minha conta (opt-in LGPD). Sem marcar, é descartado após a leitura."
              : "Entre com sua conta se quiser guardar o documento criptografado. No modo visitante, ele é processado e descartado."}
          </span>
        </label>
        {erro && (
          <div className="alert-banner error" style={{ textAlign: "left" }}>
            {erro}
          </div>
        )}
        <div className="modal-security">
          <Icon name="shield" size={17} /> Protegido com verificação NLI e regras LGPD.
        </div>
        <button className="primary-button full" onClick={() => void analisar()} disabled={enviando}>
          {enviando ? "Enviando para análise..." : "Continuar para análise"} {!enviando && <Icon name="arrow" size={18} />}
        </button>
      </div>
    </div>
  );
}

function Brand() {
  return (
    <div className="brand">
      <div className="brand-mark">
        <span>L</span>
      </div>
      <div>
        <strong>LEXAI</strong>
        <small className="!text-sm !text-[#52665d]">Direito de entender</small>
      </div>
    </div>
  );
}

const features: { icon: IconName; title: string; text: string }[] = [
  {
    icon: "file",
    title: "Decisões mais claras",
    text: "Explicações em linguagem simples com indicação direta das fontes da CLT, precedentes do TST e trechos do arquivo.",
  },
  {
    icon: "case",
    title: "Cada etapa, sem mistério",
    text: "Acompanhe as etapas do processo e entenda possíveis próximos passos sem juridiquês.",
  },
  {
    icon: "book",
    title: "Privacidade por padrão",
    text: "Guarda de originais só com opt-in criptografado e exclusão completa dos dados quando você quiser.",
  },
];

function PublicPage({
  login,
  navigate,
  signedIn,
  onAutenticado,
  onVisitante,
}: {
  login: boolean;
  navigate: (page: string) => void;
  signedIn: boolean;
  onAutenticado: (email: string, token: string) => void;
  onVisitante: () => void;
}) {
  const [modoAuth, setModoAuth] = useState<"login" | "registrar">("login");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function submitAuth(event: FormEvent) {
    event.preventDefault();
    setErro(null);
    setCarregando(true);
    try {
      const dados = await autenticar(modoAuth, email.trim(), senha);
      onAutenticado(email.trim(), dados.access_token);
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Falha ao autenticar.");
    } finally {
      setCarregando(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#f3f5f2] text-[#172923]">
      <header className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 border-b border-[#dce4df] px-6 py-5">
        <Brand />
        <nav aria-label="Navegação de apresentação" className="flex flex-wrap gap-2">
          <button
            className={`min-h-11 rounded-lg px-4 text-sm font-semibold ${!login ? "bg-[#e1ece6]" : ""}`}
            aria-current={!login ? "page" : undefined}
            onClick={() => navigate("principal")}
          >
            Página principal
          </button>
          <button
            className="min-h-11 rounded-lg bg-[#153f36] px-5 text-sm font-semibold text-white"
            aria-current={login ? "page" : undefined}
            onClick={() => navigate(signedIn ? "inicio" : "login")}
          >
            {signedIn ? "Acessar painel" : "Entrar / Criar conta"}
          </button>
        </nav>
      </header>
      {login ? (
        <main className="mx-auto grid max-w-5xl items-center gap-10 px-6 py-14 md:grid-cols-2 md:py-24">
          <div>
            <span className="text-sm font-semibold tracking-widest text-[#276b58]">BEM-VINDO AO LEXAI</span>
            <h1 className="mt-4 text-4xl font-bold leading-tight">Mais clareza para acompanhar seus direitos.</h1>
            <p className="mt-5 text-base leading-7 text-[#52665d]">
              Entre com sua conta para guardar documentos criptografados ou acesse direto no modo visitante para tirar
              dúvidas e analisar um arquivo sem armazenar originais.
            </p>
            <div className="mt-7 flex items-center gap-3 text-sm text-[#52665d]">
              <Icon name="shield" /> Protegido por criptografia e exclusão sob demanda (LGPD).
            </div>
          </div>
          <section className="rounded-2xl border border-[#dce4df] bg-white p-6 shadow-sm sm:p-9">
            <h2 className="text-2xl font-bold">{modoAuth === "login" ? "Entrar na sua conta" : "Criar nova conta"}</h2>
            <p id="login-note" className="mt-3 text-sm leading-6 text-[#52665d]">
              {modoAuth === "login"
                ? "Use seu e-mail e senha cadastrados para acessar sua sessão autenticada."
                : "Crie uma conta com senha de pelo menos 8 caracteres para habilitar guarda opt-in."}
            </p>
            <form className="mt-6 grid gap-4" aria-describedby="login-note" onSubmit={(e) => void submitAuth(e)}>
              <label className="grid gap-2 text-sm font-semibold" htmlFor="login-email">
                E-mail
                <input
                  id="login-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="voce@exemplo.com"
                  className="min-h-12 w-full rounded-lg border border-[#aebfb5] bg-white px-3 text-base font-normal"
                />
              </label>
              <label className="grid gap-2 text-sm font-semibold" htmlFor="login-senha">
                Senha (mínimo 8 caracteres)
                <input
                  id="login-senha"
                  type="password"
                  required
                  minLength={8}
                  value={senha}
                  onChange={(e) => setSenha(e.target.value)}
                  placeholder="••••••••"
                  className="min-h-12 w-full rounded-lg border border-[#aebfb5] bg-white px-3 text-base font-normal"
                />
              </label>
              {erro && <p className="error-text" role="alert">{erro}</p>}
              <button
                className="flex min-h-12 items-center justify-center gap-2 rounded-lg bg-[#176b58] px-4 text-sm font-semibold text-white"
                type="submit"
                disabled={carregando}
              >
                {carregando ? "Aguarde..." : modoAuth === "login" ? "Entrar" : "Cadastrar e entrar"}{" "}
                <Icon name="arrow" size={18} />
              </button>
            </form>
            <button
              type="button"
              className="mt-3 min-h-11 w-full rounded-lg border border-[#b8c9bf] px-4 text-sm font-semibold text-[#245544]"
              onClick={() => {
                setErro(null);
                setModoAuth(modoAuth === "login" ? "registrar" : "login");
              }}
            >
              {modoAuth === "login" ? "Não tenho conta · Criar conta" : "Já tenho conta · Entrar"}
            </button>
            <button
              type="button"
              className="mt-3 min-h-11 w-full rounded-lg bg-[#f1f6f3] px-4 text-sm font-semibold text-[#174f42]"
              onClick={onVisitante}
            >
              Continuar como visitante (sem conta)
            </button>
          </section>
        </main>
      ) : (
        <main className="mx-auto max-w-6xl px-6 py-12 md:py-20">
          <section className="grid items-center gap-10 md:grid-cols-[1.2fr_1fr]">
            <div>
              <span className="text-sm font-semibold tracking-widest text-[#276b58]">
                INTELIGÊNCIA ARTIFICIAL • DIREITO DO TRABALHO
              </span>
              <h1 className="mt-5 max-w-xl text-4xl font-bold leading-tight tracking-tight sm:text-5xl">
                Seu processo, em palavras que fazem sentido.
              </h1>
              <p className="mt-6 max-w-lg text-base leading-7 text-[#52665d]">
                O LEXAI ajuda trabalhadores a compreender decisões, termos jurídicos e etapas de processos trabalhistas,
                com verificação frase a frase contra as fontes originais.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <button
                  className="inline-flex min-h-12 items-center gap-3 rounded-lg bg-[#153f36] px-6 text-base font-semibold text-white"
                  onClick={() => navigate(signedIn ? "inicio" : "login")}
                >
                  {signedIn ? "Voltar ao meu painel" : "Entrar / Criar conta"}
                  <Icon name="arrow" />
                </button>
                {!signedIn && (
                  <button
                    className="inline-flex min-h-12 items-center gap-2 rounded-lg border border-[#b8c9bf] bg-white px-5 text-base font-semibold text-[#174f42]"
                    onClick={onVisitante}
                  >
                    Usar sem conta
                  </button>
                )}
              </div>
              <p className="mt-4 text-sm text-[#52665d]">
                O LEXAI explica o que o documento diz; não substitui advogado, Defensoria Pública ou o setor de
                atermação.
              </p>
            </div>
            <div className="rounded-3xl bg-[#153f36] p-8 text-white sm:p-10">
              <div className="mb-8 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#e6bd77] text-[#153f36]">
                <Icon name="spark" size={28} />
              </div>
              <h2 className="text-2xl font-semibold">Entender é o primeiro passo.</h2>
              <ol className="mt-7 grid gap-6">
                {[
                  "Envie um PDF ou foto do documento (ou pergunte direto ao assistente)",
                  "Entenda a explicação verificada em linguagem simples",
                  "Confira os trechos literais das fontes e converse com um profissional",
                ].map((text, i) => (
                  <li key={text} className="flex items-start gap-4 text-base leading-6">
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#8eb7a7] text-sm text-[#f2d39d]">
                      {i + 1}
                    </span>
                    {text}
                  </li>
                ))}
              </ol>
            </div>
          </section>
          <section className="mt-16" aria-labelledby="features-title">
            <h2 id="features-title" className="text-2xl font-bold">
              Como o LEXAI pode ajudar
            </h2>
            <div className="mt-6 grid gap-5 md:grid-cols-3">
              {features.map((feature) => (
                <article key={feature.title} className="rounded-xl border border-[#dce4df] bg-white p-6">
                  <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-xl bg-[#e1eee7] text-[#23634f]">
                    <Icon name={feature.icon} />
                  </div>
                  <h3 className="text-lg font-semibold">{feature.title}</h3>
                  <p className="mt-3 text-sm leading-6 text-[#52665d]">{feature.text}</p>
                </article>
              ))}
            </div>
          </section>
          <aside className="mt-8 rounded-xl border border-[#e0cba5] bg-[#fff8e9] p-5 text-sm leading-6 text-[#65502f]">
            <strong>Informação, não aconselhamento jurídico.</strong> A IA pode cometer erros. O LEXAI não substitui
            advogado, Defensoria Pública ou o setor de atermação. Confirme prazos e decisões com um profissional.
          </aside>
        </main>
      )}
      <footer className="!text-sm !text-[#52665d]">
        <span>LEXAI · Informação jurídica em linguagem simples</span>
        <span>Não substitui orientação jurídica profissional</span>
      </footer>
    </div>
  );
}

function Profile({
  email,
  visitante,
  token,
  logout,
  onApagado,
  abrirLogin,
}: {
  email: string;
  visitante: boolean;
  token: string;
  logout: () => void;
  onApagado: () => void;
  abrirLogin: () => void;
}) {
  const [msg, setMsg] = useState<string | null>(null);
  const [apagando, setApagando] = useState(false);

  async function apagarTudo() {
    if (!window.confirm("Tem certeza? Isso apagará sua conta, documentos guardados, trechos e resultados.")) {
      return;
    }
    setMsg(null);
    setApagando(true);
    try {
      await apagarDadosConta(token);
      onApagado();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Erro ao apagar dados.");
      setApagando(false);
    }
  }

  return (
    <main className="content">
      <div className="page-heading">
        <div>
          <p className="eyebrow !text-sm">MINHA CONTA E LGPD</p>
          <h1>Meu perfil</h1>
          <p className="intro !text-sm">Gerencie sua sessão e exercite seus direitos de exclusão (LGPD).</p>
        </div>
      </div>
      <section className="max-w-2xl rounded-xl border border-[#dce4df] bg-white p-6 sm:p-8">
        <div className="flex items-center gap-4">
          <div className="flex h-16 w-16 items-center justify-center rounded-full bg-[#e6bd77] text-xl font-bold text-[#24463d]">
            {iniciaisPerfil(email, visitante)}
          </div>
          <div>
            <h2 className="text-xl font-bold">{nomePerfil(email, visitante)}</h2>
            <p className="mt-1 text-sm text-[#52665d]">
              {visitante ? "Acesso sem cadastro (sem armazenamento de originais)" : "Conta autenticada no LEXAI"}
            </p>
          </div>
        </div>
        <dl className="mt-7 grid gap-5 border-t border-[#dce4df] pt-6">
          <div>
            <dt className="text-sm font-semibold text-[#52665d]">Identificação</dt>
            <dd className="mt-1 break-words text-base">{visitante ? "Visitante anônimo" : email}</dd>
          </div>
          <div>
            <dt className="text-sm font-semibold text-[#52665d]">Guarda de originais (opt-in)</dt>
            <dd className="mt-1 text-base">
              {visitante
                ? "Desativada — arquivos são apagados imediatamente após a leitura"
                : "Somente quando você marcar a opção ao enviar o documento"}
            </dd>
          </div>
        </dl>
        {msg && <p className="error-text mt-4">{msg}</p>}
        <div className="mt-6 flex flex-wrap gap-3">
          {visitante ? (
            <button className="primary-button" onClick={abrirLogin}>
              Entrar ou criar conta
            </button>
          ) : (
            <>
              <button
                className="min-h-11 rounded-lg border border-[#b8c9bf] px-5 text-sm font-semibold text-[#174f42]"
                onClick={logout}
              >
                Sair da conta
              </button>
              <button
                className="min-h-11 rounded-lg border border-[#a43c32] px-5 text-sm font-semibold text-[#96362e]"
                onClick={() => void apagarTudo()}
                disabled={apagando}
              >
                {apagando ? "Apagando..." : "Apagar meus dados (LGPD)"}
              </button>
            </>
          )}
        </div>
      </section>
    </main>
  );
}

export function App() {
  const [token, setToken] = useState<string>(() => localStorage.getItem("lexai_token") ?? "");
  const [email, setEmail] = useState<string>(() => localStorage.getItem("lexai_email") ?? "");
  const [visitante, setVisitante] = useState<boolean>(false);
  const [active, setActive] = useState<string>(() => (localStorage.getItem("lexai_token") ? "inicio" : "principal"));
  const [session, setSession] = useState(0);

  const [uploadOpen, setUploadOpen] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  const [fases, setFases] = useState<FaseCatalogo[]>([]);
  const [checklists, setChecklists] = useState<ChecklistItem[]>([]);
  const [docs, setDocs] = useState<DocumentoSessao[]>([]);
  const [docSelecionadoId, setDocSelecionadoId] = useState<string | null>(null);
  const [perguntaExterna, setPerguntaExterna] = useState<string | null>(null);

  const docCanceladores = useRef<Record<string, () => void>>({});

  useEffect(() => {
    document.title = "LEXAI · Entenda seu processo";
  }, []);

  useEffect(() => {
    void carregarFases().then(setFases);
    void carregarChecklists().then(setChecklists);
    const canceladores = docCanceladores.current;
    return () => {
      for (const fn of Object.values(canceladores)) fn();
    };
  }, []);

  const docAtual = useMemo(
    () => docs.find((d) => d.id === docSelecionadoId) ?? docs[0] ?? null,
    [docs, docSelecionadoId],
  );

  function limparSessaoLocal(destino: string) {
    for (const fn of Object.values(docCanceladores.current)) fn();
    docCanceladores.current = {};
    localStorage.removeItem("lexai_token");
    localStorage.removeItem("lexai_email");
    setToken("");
    setEmail("");
    setVisitante(false);
    setDocs([]);
    setDocSelecionadoId(null);
    setSession((v) => v + 1);
    setUploadOpen(false);
    setChatOpen(false);
    setMenuOpen(false);
    setActive(destino);
  }

  async function logout() {
    await sairSessao(token);
    limparSessaoLocal("principal");
  }

  async function aoEnviarDocumento(arquivo: File, guardar: boolean) {
    const { tarefa_id } = await enviarDocumentoApi(arquivo, guardar, token);
    const agora = new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
    const novoDoc: DocumentoSessao = {
      id: tarefa_id,
      nome: arquivo.name,
      enviadoEm: agora,
      guardar,
      etapaAtual: "na_fila",
      processando: true,
      frases: [],
      avisos: [],
    };
    setDocs((prev) => [novoDoc, ...prev]);
    setDocSelecionadoId(tarefa_id);
    setActive("processo");

    docCanceladores.current[tarefa_id] = acompanharSSE(tarefa_id, token, {
      onEvento: (ev) => {
        setDocs((prev) =>
          prev.map((d) => {
            if (d.id !== tarefa_id) return d;
            if (ev.tipo === "status") {
              return { ...d, etapaAtual: ev.etapa };
            }
            if (ev.tipo === "frase") {
              if (d.frases.some((f) => f.ordem === ev.ordem)) return d;
              return { ...d, frases: [...d.frases, ev] };
            }
            if (ev.tipo === "aviso") {
              return { ...d, avisos: [...d.avisos, limparMarkdown(ev.texto)] };
            }
            if (ev.tipo === "erro") {
              return {
                ...d,
                processando: false,
                erro: { mensagem: ev.mensagem, o_que_fazer: ev.o_que_fazer },
              };
            }
            if (ev.tipo === "concluido") {
              return { ...d, processando: false };
            }
            return d;
          }),
        );
      },
      onErro: (msg) => {
        setDocs((prev) =>
          prev.map((d) =>
            d.id === tarefa_id
              ? { ...d, processando: false, erro: { mensagem: msg, o_que_fazer: "Tente reenviar o arquivo." } }
              : d,
          ),
        );
      },
    });
  }

  const autenticado = Boolean(token);
  const dentroApp = autenticado || visitante;

  if (active === "principal" || active === "login" || !dentroApp) {
    return (
      <PublicPage
        key={active}
        login={active === "login"}
        navigate={setActive}
        signedIn={autenticado}
        onAutenticado={(mail, tk) => {
          localStorage.setItem("lexai_token", tk);
          localStorage.setItem("lexai_email", mail);
          setToken(tk);
          setEmail(mail);
          setVisitante(false);
          setActive("inicio");
        }}
        onVisitante={() => {
          setVisitante(true);
          setActive("inicio");
        }}
      />
    );
  }

  const content =
    active === "perfil" ? (
      <Profile
        email={email}
        visitante={visitante && !autenticado}
        token={token}
        logout={() => void logout()}
        onApagado={() => limparSessaoLocal("principal")}
        abrirLogin={() => {
          setVisitante(false);
          setActive("login");
        }}
      />
    ) : active === "documentos" ? (
      <Documents
        docs={docs}
        openUpload={() => setUploadOpen(true)}
        selecionarDoc={(id) => {
          setDocSelecionadoId(id);
          setActive("processo");
        }}
      />
    ) : active === "glossario" ? (
      <Glossary
        perguntarNoChat={(termo) => {
          setPerguntaExterna(termo);
          setChatOpen(true);
        }}
      />
    ) : active === "ajuda" ? (
      <Help />
    ) : active === "processo" ? (
      <Dashboard
        openUpload={() => setUploadOpen(true)}
        docAtual={docAtual}
        fases={fases}
        checklists={checklists}
      />
    ) : (
      <Home
        email={email}
        visitante={visitante && !autenticado}
        docAtual={docAtual}
        openProcess={() => setActive("processo")}
        openUpload={() => setUploadOpen(true)}
        openGlossary={() => setActive("glossario")}
      />
    );

  return (
    <div className="app-shell" key={session}>
      <NavigationSidebar
        active={active}
        setActive={setActive}
        mobileOpen={menuOpen}
        close={() => setMenuOpen(false)}
        email={email}
        visitante={visitante && !autenticado}
      />
      <ChatSidebar
        mobileOpen={chatOpen}
        close={() => setChatOpen(false)}
        token={token}
        docAtual={docAtual}
        perguntaExterna={perguntaExterna}
        consumirPerguntaExterna={() => setPerguntaExterna(null)}
      />
      <div className="app-main">
        <Header
          openUpload={() => setUploadOpen(true)}
          openChat={() => setChatOpen(true)}
          openMenu={() => setMenuOpen(true)}
          docAtual={docAtual}
        />
        {content}
        <footer>
          <span>LEXAI · Informação jurídica em linguagem simples</span>
          <span>Não substitui advogado, Defensoria Pública ou o setor de atermação</span>
        </footer>
      </div>
      {uploadOpen && (
        <UploadModal
          close={() => setUploadOpen(false)}
          autenticado={autenticado}
          aoEnviar={aoEnviarDocumento}
        />
      )}
    </div>
  );
}

export default App;
