import { useEffect, useState } from "react"
import type { FormEvent } from "react"
import { consultarProcesso, estadoServico, textoEtapa } from "./api"
import type { Instancia, Processo, Servico } from "./api"
import { primeiroNome } from "./auth"
import { baixar, semAcento, situacao } from "./estado"
import type { Atividade, DocumentoEnviado } from "./estado"
import { Icon } from "./Icon"
import { Respostas } from "./Respostas"

type Perguntar = (texto: string, documentoId?: string | null) => void

/** Datas do DataJud: ISO ou AAAAMMDDhhmmss. O que não der para ler aparece como veio. */
function data(valor: string | null) {
  if (!valor) return "sem data"
  const compacta = /^(\d{4})(\d{2})(\d{2})/.exec(valor)
  const iso = /^(\d{4})-(\d{2})-(\d{2})/.exec(valor)
  const m = iso ?? compacta
  return m ? `${m[3]}/${m[2]}/${m[1]}` : valor
}

function Titulo({ olho, titulo, texto, acao }: { olho: string; titulo: string; texto: string; acao?: React.ReactNode }) {
  return (
    <div className="page-heading">
      <div>
        <p className="eyebrow">{olho}</p>
        <h1>{titulo}</h1>
        <p className="intro">{texto}</p>
      </div>
      {acao}
    </div>
  )
}

export function Inicio({ nome, processo, documentos, atividades, ir, openUpload }: {
  nome: string
  processo: Processo | null
  documentos: DocumentoEnviado[]
  atividades: Atividade[]
  ir: (pagina: string) => void
  openUpload: () => void
}) {
  const [servico, setServico] = useState<Servico | null>(null)
  useEffect(() => {
    let vivo = true
    const checar = () => void estadoServico().then((s) => vivo && setServico(s))
    checar()
    const relogio = window.setInterval(checar, 15000)
    return () => { vivo = false; window.clearInterval(relogio) }
  }, [])
  const hoje = new Date().toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" })
  const ultimo = processo?.instancias[0]?.movimentos[0]
  const pronto = servico && servico.api && servico.fila && servico.workers > 0
  return (
    <main className="content home-content">
      <Titulo olho={hoje.toUpperCase()} titulo={`Olá, ${primeiroNome(nome)}.`} texto="Consulte um processo ou envie um documento para começar."
        acao={<div className="updated" role="status"><span className="pulse" style={pronto || !servico ? undefined : { background: "#b56818" }} />
          {!servico ? "Verificando o serviço" : pronto ? "Serviço no ar" : !servico.api ? "Servidor fora do ar" : "Análise indisponível no momento"}</div>} />
      <section className="home-process-card">
        <div className="home-process-copy">
          <div className="home-process-icon"><Icon name="case" size={23} /></div>
          <div>
            <span>SEU PROCESSO</span>
            <h2>{processo ? processo.numero : "Nenhum processo consultado"}</h2>
            <p>{!processo ? "Informe o número para ver as movimentações públicas."
              : ultimo ? `Última movimentação: ${ultimo.nome}, em ${data(ultimo.data)}.` : "A base pública não trouxe movimentações."}</p>
          </div>
        </div>
        <div className="home-process-action">
          <button onClick={() => ir("processo")}>{processo ? "Ver movimentações" : "Consultar processo"} <Icon name="arrow" size={17} /></button>
        </div>
      </section>
      <div className="home-section-head"><span>ACESSOS RÁPIDOS</span><h2>Como podemos ajudar?</h2></div>
      <section className="quick-grid">
        <button onClick={openUpload}>
          <div className="quick-icon gold"><Icon name="upload" size={21} /></div>
          <div><strong>Analisar documento</strong><span>Envie um PDF ou uma foto</span></div><Icon name="arrow" size={17} />
        </button>
        <button onClick={() => ir("documentos")}>
          <div className="quick-icon green"><Icon name="file" size={21} /></div>
          <div><strong>Seus documentos</strong><span>{documentos.length} enviado(s) nesta sessão</span></div><Icon name="arrow" size={17} />
        </button>
        <button onClick={() => ir("glossario")}>
          <div className="quick-icon blue"><Icon name="book" size={21} /></div>
          <div><strong>Consultar glossário</strong><span>Entenda termos sem juridiquês</span></div><Icon name="arrow" size={17} />
        </button>
      </section>
      <section className="home-panel" style={{ marginTop: 14 }}>
        <div className="home-panel-head"><div><span>ATIVIDADE DESTA SESSÃO</span><h2>Últimas atualizações</h2></div></div>
        {atividades.length === 0 && <p className="empty">Nada ainda. O que você consultar ou enviar aparece aqui.</p>}
        {atividades.slice(0, 6).map((a) => (
          <button className="activity-item activity-button" key={a.id} onClick={() => ir(a.pagina)}>
            <div className="activity-dot current"><Icon name={a.pagina === "processo" ? "case" : "file"} size={15} /></div>
            <div><strong>{a.titulo}</strong><p>{a.detalhe}</p><span>{a.quando.toLocaleString("pt-BR")}</span></div>
          </button>
        ))}
      </section>
    </main>
  )
}

function Grau({ instancia, perguntar }: { instancia: Instancia; perguntar: Perguntar }) {
  const [todas, setTodas] = useState(false)
  const lista = todas ? instancia.movimentos : instancia.movimentos.slice(0, 10)
  return (
    <section className="card">
      <div className="card-head">
        <div>
          <span className="section-label">{instancia.grau ?? "INSTÂNCIA"} · {instancia.orgao_julgador ?? "órgão não informado"}</span>
          <h2>{instancia.classe ?? "Classe não informada"}</h2>
        </div>
      </div>
      <p className="meta">Ajuizado em {data(instancia.ajuizamento)} · base atualizada em {data(instancia.atualizado_em)}</p>
      {instancia.assuntos.length > 0 && <p className="meta">Assuntos: {instancia.assuntos.join(", ")}</p>}
      <ol className="movements">
        {lista.map((m, i) => (
          <li key={i}>
            <time>{data(m.data)}</time>
            <div>
              <strong>{m.nome}</strong>
              {m.complementos.length > 0 && <span>{m.complementos.join(", ")}</span>}
              <button className="quiet-button" onClick={() => perguntar(`O que significa a movimentação "${m.nome}" em um processo trabalhista?`)}>Explicar</button>
            </div>
          </li>
        ))}
      </ol>
      {instancia.movimentos.length === 0 && <p className="empty">Sem movimentações na base pública.</p>}
      {instancia.movimentos.length > 10 && (
        <button className="source-link" onClick={() => setTodas(!todas)}>
          {todas ? "Mostrar menos" : `Ver ${instancia.movimentos.length} movimentações`}
        </button>
      )}
    </section>
  )
}

export function MeuProcesso({ processo, consultado, perguntar }: {
  processo: Processo | null
  consultado: (p: Processo) => void
  perguntar: Perguntar
}) {
  const [numero, setNumero] = useState(processo?.numero ?? "")
  const [buscando, setBuscando] = useState(false)
  const [erro, setErro] = useState("")
  async function consultar(e: FormEvent) {
    e.preventDefault()
    setBuscando(true)
    setErro("")
    try {
      consultado(await consultarProcesso(numero))
    } catch (falha) {
      setErro((falha as Error).message)
    }
    setBuscando(false)
  }
  return (
    <main className="content">
      <Titulo olho="BASE PÚBLICA DO DATAJUD (CNJ)" titulo="Meu processo" texto="Informe o número de um processo trabalhista para ver as movimentações." />
      <form className="card lookup" onSubmit={consultar}>
        <label htmlFor="numero-processo">Número do processo</label>
        <div>
          <input id="numero-processo" value={numero} onChange={(e) => setNumero(e.target.value)} placeholder="0000000-00.0000.5.00.0000" inputMode="numeric" required />
          <button className="primary-button" disabled={buscando || !numero.trim()}><Icon name="search" size={17} /> {buscando ? "Consultando..." : "Consultar"}</button>
        </div>
        <p className="meta">O número é enviado ao CNJ. Consulte apenas processos seus ou com autorização.</p>
        {erro && <p className="answer-error" role="alert">{erro}</p>}
      </form>
      {processo && (
        <div className="dashboard-grid" style={{ marginTop: 20 }}>
          <div className="main-column">
            <p className="meta"><strong>{processo.numero}</strong> · {processo.tribunal}</p>
            {processo.instancias.map((instancia, i) => <Grau key={`${processo.numero}-${i}`} instancia={instancia} perguntar={perguntar} />)}
            <section className="notice-box">{processo.avisos.map((a) => <p key={a}>{a}</p>)}</section>
          </div>
        </div>
      )}
    </main>
  )
}

export function Documentos({ documentos, openUpload, perguntar, remover }: {
  documentos: DocumentoEnviado[]
  openUpload: () => void
  perguntar: Perguntar
  remover: (tarefaId: string) => void
}) {
  const [busca, setBusca] = useState("")
  const [aberto, setAberto] = useState<string | null>(documentos[0]?.tarefaId ?? null)
  const maisNovo = documentos[0]?.tarefaId
  useEffect(() => { if (maisNovo) setAberto(maisNovo) }, [maisNovo])
  const filtrados = documentos.filter((d) => semAcento(d.nome).includes(semAcento(busca)))
  const rotulo = { analisando: "Analisando", concluido: "Analisado", falhou: "Falhou" }
  return (
    <main className="content">
      <Titulo olho="ARQUIVOS DESTA SESSÃO" titulo="Seus documentos" texto="Os documentos enviados ficam nesta lista até você sair ou recarregar a página."
        acao={<button className="primary-button" onClick={openUpload}><Icon name="upload" size={18} /> Enviar documento</button>} />
      <div className="document-toolbar">
        <label className="search-box"><Icon name="search" size={18} /><input placeholder="Buscar documento" aria-label="Buscar documento" value={busca} onChange={(e) => setBusca(e.target.value)} /></label>
        <span>{filtrados.length} de {documentos.length}</span>
      </div>
      {documentos.length === 0 && <p className="empty">Nenhum documento enviado ainda.</p>}
      {documentos.length > 0 && filtrados.length === 0 && <p className="empty">Nenhum documento com esse nome.</p>}
      <div className="main-column">
        {filtrados.map((d) => {
          const estado = situacao(d)
          return (
            <section className="documents-list" key={d.tarefaId}>
              <button className="document-row" aria-expanded={aberto === d.tarefaId} onClick={() => setAberto(aberto === d.tarefaId ? null : d.tarefaId)}>
                <div className="file-tile"><Icon name="file" /></div>
                <div className="document-name"><strong>{d.nome}</strong><span>{estado === "analisando" ? textoEtapa(d.eventos) : rotulo[estado]}</span></div>
                <span className="document-date">{d.enviadoEm.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</span>
                <span className="analyzed">{estado === "concluido" && <Icon name="check" size={14} />} {rotulo[estado]}</span>
                <Icon name="chevron" size={18} />
              </button>
              {aberto === d.tarefaId && (
                <div className="document-detail" aria-live="polite">
                  <div className="document-actions">
                    <button className="secondary-button" onClick={() => baixar(d.arquivo)}><Icon name="download" size={16} /> Baixar</button>
                    <button className="secondary-button" disabled={!d.eventos.some((e) => e.tipo === "frase")} onClick={() => perguntar("O que foi decidido neste documento?", d.tarefaId)}><Icon name="spark" size={16} /> Perguntar sobre ele</button>
                    <button className="quiet-button" onClick={() => remover(d.tarefaId)}>Remover da lista</button>
                  </div>
                  <Respostas eventos={d.eventos} />
                </div>
              )}
            </section>
          )
        })}
      </div>
    </main>
  )
}

const TERMOS: [string, string][] = [
  ["Aviso prévio", "Comunicação antecipada do fim do contrato, ou o pagamento que a substitui."],
  ["FGTS", "Depósito mensal feito pelo empregador em uma conta vinculada ao trabalhador."],
  ["Justa causa", "Falta grave que permite encerrar o contrato sem algumas verbas."],
  ["Prescrição", "Perda do prazo para cobrar um direito na Justiça."],
  ["Procedente", "Pedido aceito pelo juiz."],
  ["Improcedente", "Pedido recusado pelo juiz."],
  ["Reclamante", "Quem entrou com a ação, em geral o trabalhador."],
  ["Reclamada", "Quem é processado, em geral o empregador."],
  ["Recurso ordinário", "Pedido para que o Tribunal reveja uma sentença dada pelo juiz de primeira instância."],
  ["Sentença", "Decisão do juiz que analisa os pedidos feitos no processo."],
  ["Súmula", "Entendimento consolidado do TST sobre um tema."],
  ["Trânsito em julgado", "Momento em que não é mais possível apresentar recursos contra uma decisão."],
  ["Verbas rescisórias", "Valores pagos ao trabalhador quando o contrato termina."],
]

export function Glossario({ perguntar }: { perguntar: Perguntar }) {
  const [busca, setBusca] = useState("")
  const termos = TERMOS.filter(([nome, texto]) => semAcento(`${nome} ${texto}`).includes(semAcento(busca)))
  return (
    <main className="content">
      <Titulo olho="SEM JURIDIQUÊS" titulo="Glossário jurídico" texto="Explicações diretas para termos comuns em processos trabalhistas." />
      <label className="glossary-search search-box"><Icon name="search" size={19} /><input placeholder="Busque um termo, como “sentença”" aria-label="Buscar termo" value={busca} onChange={(e) => setBusca(e.target.value)} /></label>
      {termos.length === 0 && (
        <p className="empty">Termo não encontrado. <button className="quiet-button" onClick={() => perguntar(`O que significa "${busca}" no Direito do Trabalho?`)}>Perguntar ao assistente</button></p>
      )}
      <section className="glossary-grid">
        {termos.map(([nome, texto]) => (
          <article className="term-card" key={nome}>
            <span>{nome.slice(0, 1)}</span>
            <div><h2>{nome}</h2><p>{texto}</p>
              <button onClick={() => perguntar(`O que é ${nome.toLowerCase()} no Direito do Trabalho?`)}>Perguntar ao assistente <Icon name="arrow" size={15} /></button>
            </div>
          </article>
        ))}
      </section>
    </main>
  )
}
