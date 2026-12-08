import { useEffect, useState } from "react"
import type { FormEvent } from "react"
import { catalogoFases, consultarProcesso, estadoServico, textoEtapa } from "./api"
import type { AfirmacaoDataJud, CatalogoFases, ExplicacaoDataJud, FaseCatalogo, Instancia, MovimentoExplicado, Processo, Servico } from "./api"
import { aceitarTermos, primeiroNome } from "./auth"
import { TEXTO_TERMOS } from "./termos"
import { baixar, semAcento, situacao, temFrases } from "./estado"
import type { Atividade, DocumentoEnviado } from "./estado"
import { Icon } from "./Icon"
import { Respostas } from "./Respostas"
import { avisosDoDocumento, DATAJUD_SEM_TEXTO, dataBr, etapas, faseDoCatalogo, leitura, principal } from "./painel"
import type { Frase } from "./painel"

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

export function Inicio({ nome, processo, documentos, atividades, conhecidos, ir, openUpload, carregarExemplo }: {
  nome: string
  processo: Processo | null
  documentos: DocumentoEnviado[]
  atividades: Atividade[]
  conhecidos: { rotulo: string; feito: boolean }[]
  ir: (pagina: string) => void
  openUpload: () => void
  carregarExemplo: () => void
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
  const documento = principal(documentos)
  const ultimo = processo?.instancias[0]?.movimentos[0]
  const decisao = leitura(documento).resumo[1]?.texto ?? leitura(documento).resumo[0]?.texto
  const pronto = servico && servico.api && servico.fila && servico.workers > 0
  const feitos = conhecidos.filter((c) => c.feito).length
  return (
    <main className="content home-content">
      <Titulo olho={hoje.toUpperCase()} titulo={`Olá, ${primeiroNome(nome)}.`} texto="Veja o que merece sua atenção hoje."
        acao={<div className="updated" role="status"><span className="pulse" style={pronto || !servico ? undefined : { background: "#b56818" }} />
          {!servico ? "Verificando o serviço" : pronto ? "Serviço no ar" : !servico.api ? "Servidor fora do ar" : "Análise indisponível no momento"}</div>} />
      <section className="home-process-card">
        <div className="home-process-copy">
          <div className="home-process-icon"><Icon name="case" size={23} /></div>
          <div>
            <span>SEU PROCESSO</span>
            <h2>{processo ? processo.numero : documento ? documento.nome : "Vamos entender seu processo?"}</h2>
            <p>{ultimo ? `Última movimentação: ${ultimo.nome}, em ${dataBr(ultimo.data)}.`
              : decisao ?? (documento ? "O documento está em análise." : "Consulte pelo número, envie uma decisão ou comece com um documento de exemplo.")}</p>
          </div>
        </div>
        <div className="home-process-action">
          <span><i /> {documento && situacao(documento) === "analisando" ? "Análise em andamento" : processo || documento ? "Pronto para consulta" : "Comece por aqui"}</span>
          <button onClick={() => (processo || documento ? ir("processo") : carregarExemplo())}>
            {processo || documento ? "Acessar processo" : "Ver um exemplo"} <Icon name="arrow" size={17} />
          </button>
        </div>
      </section>
      <div className="home-section-head"><span>ACESSOS RÁPIDOS</span><h2>Como podemos ajudar?</h2></div>
      <section className="quick-grid">
        <button onClick={() => ir("processo")}>
          <div className="quick-icon green"><Icon name="spark" size={21} /></div>
          <div><strong>Entender a decisão</strong><span>Etapas e explicação em linguagem simples</span></div><Icon name="arrow" size={17} />
        </button>
        <button onClick={openUpload}>
          <div className="quick-icon gold"><Icon name="upload" size={21} /></div>
          <div><strong>Analisar documento</strong><span>Envie um novo PDF ou imagem</span></div><Icon name="arrow" size={17} />
        </button>
        <button onClick={() => ir("glossario")}>
          <div className="quick-icon blue"><Icon name="book" size={21} /></div>
          <div><strong>Consultar glossário</strong><span>Entenda termos sem juridiquês</span></div><Icon name="arrow" size={17} />
        </button>
      </section>
      <section className="home-lower-grid">
        <div className="home-panel">
          <div className="home-panel-head">
            <div><span>ATIVIDADE DESTA SESSÃO</span><h2>Últimas atualizações</h2></div>
            <button onClick={() => ir("documentos")}>Ver documentos</button>
          </div>
          {atividades.length === 0 && (
            <div className="activity-item">
              <div className="activity-dot"><Icon name="clock" size={15} /></div>
              <div><strong>Nada por enquanto</strong><p>O que você consultar, enviar ou perguntar aparece aqui.</p></div>
            </div>
          )}
          {atividades.slice(0, 4).map((a, i) => (
            <button className="activity-item activity-button" key={a.id} onClick={() => ir(a.pagina)}>
              <div className={`activity-dot ${i === 0 ? "current" : ""}`}><Icon name={a.pagina === "processo" ? "case" : "file"} size={15} /></div>
              <div><strong>{a.titulo}</strong><p>{a.detalhe}</p><span>{a.quando.toLocaleString("pt-BR")}</span></div>
            </button>
          ))}
        </div>
        <div className="home-panel understanding-panel">
          <div className="understanding-icon"><Icon name="shield" size={22} /></div>
          <span>COMPREENSÃO DO PROCESSO</span>
          <h2>{feitos === conhecidos.length ? "Você está por dentro" : feitos ? "Continue explorando" : "Primeiros passos"}</h2>
          <ul className="checklist">
            {conhecidos.map((c) => <li key={c.rotulo} className={c.feito ? "done" : ""}><Icon name={c.feito ? "check" : "clock"} size={14} /> {c.rotulo}</li>)}
          </ul>
          <div className="understanding-bar"><span style={{ width: `${(feitos / conhecidos.length) * 100}%` }} /></div>
          <small>{feitos} de {conhecidos.length} passos feitos nesta sessão</small>
        </div>
      </section>
    </main>
  )
}

/** O DataJud repete o mesmo andamento no mesmo dia (duas "Publicação", por exemplo): mostra uma vez, com a contagem. */
function agruparRepetidos(movimentos: Instancia["movimentos"]) {
  const saida: (Instancia["movimentos"][number] & { vezes: number })[] = []
  for (const m of movimentos) {
    const anterior = saida[saida.length - 1]
    const igual = anterior && (anterior.data ?? "").slice(0, 10) === (m.data ?? "").slice(0, 10) && anterior.nome === m.nome
      && anterior.complementos.join("|") === m.complementos.join("|")
    if (igual) anterior.vezes += 1
    else saida.push({ ...m, vezes: 1 })
  }
  return saida
}

function Grau({ instancia, perguntar }: { instancia: Instancia; perguntar: Perguntar }) {
  const [todas, setTodas] = useState(false)
  const [aberto, setAberto] = useState<number | null>(null)
  const lista = agruparRepetidos(todas ? instancia.movimentos : instancia.movimentos.slice(0, 10))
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
              <strong>{m.nome}{m.vezes > 1 && <small className="repeticoes"> · {m.vezes} registros no mesmo dia</small>}</strong>
              {m.complementos.length > 0 && <span>{m.complementos.join(", ")}</span>}
              {m.significado ? (
                <button className="quiet-button" aria-expanded={aberto === i} onClick={() => setAberto(aberto === i ? null : i)}>{aberto === i ? "Ocultar" : "Explicar"}</button>
              ) : (
                <button className="quiet-button" onClick={() => perguntar(`O que significa a movimentação "${m.nome}" em um processo trabalhista?`)}>Explicar</button>
              )}
              {aberto === i && m.significado && (
                <div className="mov-explicacao">
                  <p><strong>{m.rotulo}:</strong> {m.significado}</p>
                  <button className="source-link" onClick={() => perguntar(`O que significa a movimentação "${m.nome}" em um processo trabalhista?`)}>Perguntar mais ao assistente</button>
                </div>
              )}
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

type Aba = "resumo" | "pedidos" | "fundamentos"
const ABAS: [Aba, string][] = [["resumo", "Resumo"], ["pedidos", "Pedidos analisados"], ["fundamentos", "Fundamentos"]]
// Sem decisão lida, as abas dizem o que os andamentos mostram e o que eles não mostram.
const ABAS_DATAJUD: [Aba, string][] = [["resumo", "Resumo"], ["pedidos", "O que dá para saber"], ["fundamentos", "O que não dá para saber"]]

/** Movimentações citadas por uma frase da explicação do DataJud, para conferir no histórico. */
function refsDataJud(refs: string[], movs: Map<string, MovimentoExplicado>): string {
  return refs.map((r) => movs.get(r)).filter((m): m is MovimentoExplicado => !!m).map((m) => `${m.nome} (${m.data_exibicao})`).join("; ")
}

/** "Entenda a decisão" só com a consulta ao DataJud: o que os andamentos dizem, sem o texto da decisão. */
function ExplicacaoDoDataJud({ explicacao, aba }: { explicacao: ExplicacaoDataJud; aba: Aba }) {
  const citadas = Object.values(explicacao.citadas ?? {}).map((m) => ({ ...m, significado: "" }))
  const movs = new Map<string, MovimentoExplicado>([...citadas, ...explicacao.linha_do_tempo, explicacao.ultima].map((m) => [m.id, m]))
  const lista = (itens: AfirmacaoDataJud[]) => (
    <ul className="datajud-frases">
      {itens.map((a, i) => {
        const fonte = refsDataJud(a.refs, movs)
        return <li key={i}><p>{a.texto}</p>{fonte ? <small>Fonte: DataJud · {fonte}</small> : a.fonte && <small>Fonte: {a.fonte}</small>}</li>
      })}
    </ul>
  )
  if (aba === "resumo") return (
    <>
      {lista(explicacao.resumo)}
      {explicacao.relacoes.length > 0 && lista(explicacao.relacoes)}
    </>
  )
  if (aba === "pedidos") return (
    <>
      <p className="meta">Os pedidos da ação não aparecem no DataJud. Pelos andamentos, dá para dizer:</p>
      {lista(explicacao.permitem_concluir)}
    </>
  )
  return (
    <>
      <p className="meta">Os fundamentos estão no texto da decisão, que o DataJud não traz. Pelos andamentos não dá para saber:</p>
      <ul className="datajud-frases">{explicacao.nao_permitem_concluir.map((t) => <li key={t}><p>{t}</p></li>)}</ul>
    </>
  )
}

/** Arquivo enviado que não virou explicação: mostra o que o worker disse, em vez de pedir um envio que já foi feito. */
function DocumentoSemLeitura({ nome, avisos, comDataJud, openUpload }: { nome: string; avisos: string[]; comDataJud: boolean; openUpload: () => void }) {
  return (
    <div className="notice-box" role="status">
      <p><strong>Não consegui ler “{nome}” como uma decisão.</strong></p>
      {avisos.map((a) => <p key={a}>{a}</p>)}
      {comDataJud && <p>{DATAJUD_SEM_TEXTO}</p>}
      <button className="link-button" onClick={openUpload}>Enviar outro arquivo <Icon name="arrow" size={17} /></button>
    </div>
  )
}

/** Orientações gerais do catálogo para a fase que o DataJud indica. Não são sobre a decisão do caso, que o DataJud não traz. */
function PassosDaFase({ fase, etapa, rascunho }: { fase: FaseCatalogo; etapa: string; rascunho: boolean }) {
  return (
    <>
      <p className="meta">Pela consulta ao DataJud, o processo parece estar na etapa <strong>{etapa}</strong>. Em geral, nesta fase ({fase.titulo.toLowerCase()}): {fase.resumo}</p>
      {fase.proximos_passos_possiveis.map((passo, i) => (
        <div className="next-item" key={passo}>
          <div className="number">{i + 1}</div>
          <div><strong>Orientação geral · {fase.titulo}</strong><p>{passo}</p></div>
        </div>
      ))}
      {fase.exige_advogado && fase.aviso_sumula_425 && <p className="warning">{fase.aviso_sumula_425}</p>}
      <p className="warning" style={{ marginTop: 14 }}>
        Informação geral sobre a fase, não sobre o seu caso: o DataJud mostra só os andamentos, sem o texto da decisão. Confirme prazos com um profissional.
        {rascunho && " Conteúdo em revisão jurídica."}
      </p>
    </>
  )
}

function Frases({ frases, vazio }: { frases: Frase[]; vazio: string }) {
  if (!frases.length) return <p>{vazio}</p>
  return <Respostas eventos={[...frases, { tipo: "concluido", versoes: {} }]} />
}

export function MeuProcesso({ comConta, termosPendentes, termosAceitos, processo, documentos, consultado, perguntar, openUpload, carregarExemplo, ir }: {
  comConta: boolean
  termosPendentes: boolean
  termosAceitos: () => void
  processo: Processo | null
  documentos: DocumentoEnviado[]
  consultado: (p: Processo) => void
  perguntar: Perguntar
  openUpload: () => void
  carregarExemplo: () => void
  ir: (pagina: string) => void
}) {
  const [numero, setNumero] = useState(processo?.numero ?? "")
  const [buscando, setBuscando] = useState(false)
  const [erro, setErro] = useState("")
  const [aba, setAba] = useState<Aba>("resumo")
  const [detalhes, setDetalhes] = useState(false)
  const [verFase, setVerFase] = useState(false)
  const [marcado, setMarcado] = useState(false)
  const podeConsultar = comConta && !termosPendentes
  async function aceitar() {
    setErro("")
    try {
      await aceitarTermos()
      termosAceitos()
    } catch (falha) {
      setErro((falha as Error).message)
    }
  }
  const documento = principal(documentos)
  const { resumo, pedidos, proximos, fundamentos } = leitura(documento)
  const linha = etapas(processo, documento)
  const atual = linha.find((e) => e.estado === "current")
  const analisando = documento !== null && situacao(documento) === "analisando"
  const aguarde = analisando ? "A análise está em andamento; o conteúdo aparece aqui conforme fica pronto." : null
  const semDocumento = "Envie uma decisão ou use o documento de exemplo para ver a explicação."
  const [catalogo, setCatalogo] = useState<CatalogoFases | null>(null)
  useEffect(() => {
    if (processo && !catalogo) void catalogoFases().then(setCatalogo)
  }, [processo, catalogo])
  // Arquivo que terminou sem frases (foto ruim, captura de tela, falha): o aviso do worker aparece na tela.
  const avisosDoc = avisosDoDocumento(documento)
  const docSemLeitura = documento !== null && !analisando && !temFrases(documento) && avisosDoc.length > 0
  const semDecisao = processo ? DATAJUD_SEM_TEXTO : semDocumento
  // Sem decisão lida (nenhum arquivo, ou arquivo sem leitura), a aba explica os andamentos do DataJud.
  const explicacaoDataJud = processo?.explicacao ?? null
  const usaDataJud = explicacaoDataJud !== null && !aguarde && (documento === null || docSemLeitura)
  const idFase = faseDoCatalogo(processo, atual)
  const faseGeral = catalogo?.fases.find((f) => f.id === idFase) ?? null
  const semFaseDataJud = atual
    ? `A consulta ao DataJud indica a etapa “${atual.nome}”, mas ainda não há orientação geral cadastrada para ela. Envie a decisão para ver o que costuma vir depois, com a fonte de cada passo.`
    : "A consulta ao DataJud não trouxe andamentos suficientes para indicar a fase. Envie a decisão para ver o que costuma vir depois, com a fonte de cada passo."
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
      <Titulo olho={processo ? `PROCESSO Nº ${processo.numero}` : "SEU PROCESSO"} titulo="Meu processo"
        texto="Acompanhe a situação, as decisões e os possíveis próximos passos."
        acao={<div className="updated"><span className="pulse" /> {documento ? `Documento: ${documento.nome}` : processo ? `Consulta ao DataJud · ${processo.tribunal}` : "Aguardando informações"}</div>} />

      <form className="card lookup" onSubmit={consultar}>
        <label htmlFor="numero-processo">Consultar pelo número (base pública do DataJud)</label>
        <div>
          <input id="numero-processo" value={numero} onChange={(e) => setNumero(e.target.value)} placeholder="0000000-00.0000.5.00.0000" inputMode="numeric" required disabled={!podeConsultar} />
          <button className="primary-button" disabled={!podeConsultar || buscando || !numero.trim()}><Icon name="search" size={17} /> {buscando ? "Consultando..." : "Consultar"}</button>
        </div>
        <p className="meta">{comConta
          ? "O número é enviado ao CNJ. O resultado não é gravado na sua conta; fica na memória do servidor por 5 minutos. Consulte apenas processos seus ou com autorização."
          : "Para consultar um processo, entre na sua conta. Na demonstração, use o documento de exemplo."}</p>
        {comConta && termosPendentes && (
          <div>
            <label className="meta"><input type="checkbox" checked={marcado} onChange={(e) => setMarcado(e.target.checked)} /> {TEXTO_TERMOS}</label>
            <button type="button" className="primary-button" disabled={!marcado} onClick={() => void aceitar()}>Aceitar os termos</button>
          </div>
        )}
        {erro && <p className="answer-error" role="alert">{erro}</p>}
      </form>

      <section className="status-card" style={{ marginTop: 20 }}>
        <div className="status-main">
          <span className="section-label">FASE INDICADA</span>
          <div className="status-title">
            <div className="status-symbol"><Icon name="case" size={24} /></div>
            <div>
              <h2>{atual ? atual.nome : "Ainda sem informações"}</h2>
              <p>{atual ? atual.detalhe : "Consulte o número ou envie um documento."}{atual && processo?.explicacao ? ` · último andamento em ${processo.explicacao.ultima.data_exibicao}` : ""}</p>
            </div>
          </div>
        </div>
        <div className="status-detail">
          <span>O que isso significa?</span>
          <p>{atual ? "É um indício a partir do que você informou. Pode haver atos mais recentes que não aparecem aqui."
            : "Com uma consulta ou um documento, o Lexai mostra em que etapa o processo parece estar."}</p>
        </div>
        {atual
          ? faseGeral
            ? <button className="link-button" aria-expanded={verFase} onClick={() => setVerFase(!verFase)}>{verFase ? "Ocultar explicação" : "Entender esta fase"} <Icon name="arrow" size={17} /></button>
            : <button className="link-button" onClick={() => perguntar(`O que significa a fase de ${atual.nome.toLowerCase()} em um processo trabalhista?`)}>Entender esta fase <Icon name="arrow" size={17} /></button>
          : <button className="link-button" onClick={carregarExemplo}>Ver um exemplo <Icon name="arrow" size={17} /></button>}
      </section>

      {verFase && faseGeral && atual && (
        <section className="card fase-explicada" aria-label="Explicação da fase">
          <span className="section-label">ENTENDER ESTA FASE</span>
          <h2>{faseGeral.titulo}</h2>
          <p>{faseGeral.resumo}</p>
          {processo?.explicacao && (
            <p><strong>Último andamento no DataJud:</strong> “{processo.explicacao.ultima.nome}”, em {processo.explicacao.ultima.data_exibicao}. {processo.explicacao.ultima.significado}</p>
          )}
          {faseGeral.aviso_sumula_425 && <p className="warning">{faseGeral.aviso_sumula_425}</p>}
          <p className="meta">
            {faseGeral.exige_advogado ? "Nesta fase, os atos costumam exigir advogado. " : ""}
            Informação geral sobre a fase{catalogo?.status !== "aprovado" ? " (conteúdo em revisão jurídica)" : ""}, não sobre o seu caso. Os próximos passos possíveis estão em “Possíveis próximos passos”.
          </p>
          <button className="source-link" onClick={() => perguntar(`O que significa a fase de ${atual.nome.toLowerCase()} em um processo trabalhista?`)}>Perguntar mais ao assistente</button>
        </section>
      )}

      <div className="dashboard-grid">
        <div className="main-column">
          <section className="card process-card">
            <div className="card-head">
              <div><span className="section-label">SEU CAMINHO ATÉ AQUI</span><h2>Acompanhe as etapas</h2></div>
              {processo && <button className="quiet-button" aria-expanded={detalhes} onClick={() => setDetalhes(!detalhes)}>{detalhes ? "Ocultar detalhes" : "Ver detalhes"}</button>}
            </div>
            <div className="timeline">
              {linha.map((etapa, i) => (
                <div className={`stage ${etapa.estado}`} key={etapa.nome}>
                  <div className="stage-track">
                    <div className="stage-dot">{etapa.estado === "done" ? <Icon name="check" size={15} /> : i + 1}</div>
                    {i < linha.length - 1 && <div className="line" />}
                  </div>
                  <div className="stage-copy"><strong>{etapa.nome}</strong><span>{etapa.detalhe}</span>{etapa.estado === "current" && <em>Você está aqui</em>}</div>
                </div>
              ))}
            </div>
          </section>

          {processo && (detalhes || !documento) && (
            <>
              <p className="meta"><strong>{processo.numero}</strong> · {processo.tribunal}</p>
              {processo.instancias.map((instancia, i) => <Grau key={`${processo.numero}-${i}`} instancia={instancia} perguntar={perguntar} />)}
            </>
          )}
          {processo && <section className="notice-box">{processo.avisos.map((a) => <p key={a}>{a}</p>)}</section>}

          <section className="card explanation-card">
            <div className="card-head">
              <div><span className="section-label">{usaDataJud ? "ENTENDA O PROCESSO" : "ENTENDA A DECISÃO"}</span><h2>{usaDataJud ? "O que os andamentos mostram" : "Resumo em linguagem simples"}</h2></div>
              <div className="confidence"><Icon name="shield" size={15} /> Com fontes</div>
            </div>
            <div className="tabs" role="tablist">
              {(usaDataJud ? ABAS_DATAJUD : ABAS).map(([id, rotulo]) => <button key={id} role="tab" aria-selected={aba === id} className={aba === id ? "selected" : ""} onClick={() => setAba(id)}>{rotulo}</button>)}
            </div>
            {docSemLeitura && documento && <DocumentoSemLeitura nome={documento.nome} avisos={avisosDoc} comDataJud={processo !== null && !explicacaoDataJud} openUpload={openUpload} />}
            {usaDataJud && explicacaoDataJud ? <div className="tab-content"><ExplicacaoDoDataJud explicacao={explicacaoDataJud} aba={aba} /></div> : docSemLeitura ? null : (
            <div className="tab-content">
              {aba === "resumo" && <Frases frases={resumo} vazio={aguarde ?? semDecisao} />}
              {aba === "pedidos" && (pedidos.length ? (
                <div className="request-list">
                  {pedidos.map((p) => {
                    const negado = p.resultado.startsWith("não")
                    return (
                      <div key={p.nome}>
                        <span className={`result ${negado ? "denied" : "accepted"}`}>{negado ? "—" : <Icon name="check" size={14} />}</span>
                        <p><strong>{p.nome}</strong><small>{p.resultado[0].toUpperCase() + p.resultado.slice(1)}</small></p>
                      </div>
                    )
                  })}
                </div>
              ) : <p>{aguarde ?? (documento ? "Não identifiquei pedidos neste documento." : semDecisao)}</p>)}
              {aba === "fundamentos" && <Frases frases={fundamentos} vazio={aguarde ?? (documento ? "Não há explicação jurídica para este documento." : semDecisao)} />}
            </div>
            )}
            <div className="source-row">
              <div><Icon name="quote" size={17} /><span>{usaDataJud ? <>Explicação baseada nos <strong>andamentos do DataJud (CNJ)</strong>, que não trazem o texto das decisões. Para entender uma decisão, envie o PDF ou uma foto dela.</> : documento ? <>Explicação baseada em <strong>{documento.nome}</strong>.</> : "As fontes aparecem junto de cada frase."}</span></div>
              {documento && <button onClick={() => ir("documentos")}>Ver análise completa</button>}
            </div>
          </section>

          <section className="card next-card">
            <div className="card-head">
              <div><span className="section-label">POSSÍVEIS PRÓXIMOS PASSOS</span><h2>O que pode acontecer agora</h2></div>
              <Icon name="clock" size={23} />
            </div>
            {proximos.length === 0 && faseGeral && atual && !aguarde && <PassosDaFase fase={faseGeral} etapa={atual.nome} rascunho={catalogo?.status !== "aprovado"} />}
            {proximos.length === 0 && !(faseGeral && atual && !aguarde) && (
              <div className="next-item"><div className="number">?</div><div><strong>Ainda sem informações</strong><p>{aguarde ?? (processo ? semFaseDataJud : docSemLeitura ? "Não consegui ler o arquivo enviado. Envie a decisão em PDF ou uma foto nítida." : semDocumento)}</p></div></div>
            )}
            {proximos.slice(0, 5).map((f, i) => (
              <div className="next-item" key={f.ordem}>
                <div className="number">{i + 1}</div>
                <div><strong>{f.fonte}</strong><p>{f.texto}</p></div>
              </div>
            ))}
            {proximos.length > 0 && <p className="warning" style={{ marginTop: 14 }}>Informação geral. Confirme prazos com um profissional.</p>}
          </section>
        </div>

        <aside className="right-column">
          <section className="document-card">
            <div className="doc-icon"><Icon name="file" size={21} /></div>
            <div>
              <span>DOCUMENTO MAIS RECENTE</span>
              <strong>{documento?.nome ?? "Nenhum documento"}</strong>
              <small>{documento ? `${Math.max(1, Math.round(documento.arquivo.size / 1024))} KB · enviado às ${documento.enviadoEm.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : "Envie um PDF ou uma foto"}</small>
            </div>
            {documento && <button aria-label="Baixar documento" onClick={() => baixar(documento.arquivo)}><Icon name="download" size={18} /></button>}
          </section>
          <button className="add-document" onClick={openUpload}><Icon name="upload" size={19} /> {documento ? "Analisar outro documento" : "Analisar um documento"}</button>
        </aside>
      </div>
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
