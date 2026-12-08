"""Explicação por regras das movimentações de um processo no DataJud (sem LLM e sem rede).

Compartilhada pelo app (backend: tela "Meu processo") e pelo Agente de Explicação Processual do worker
(`worker/evidencia/consulta_processual/explicacao.py`, que pode reescrever o resumo com a LLM). Movida do worker em
08/12/2026 porque a imagem do backend não leva `worker/evidencia`.

`analisar(historico)`: movimentações da mais recente para a mais antiga, cada uma com 'id' (M1 = a mais antiga),
'data_exibicao' (dd/mm/aaaa), 'nome' e 'complementos'; opcionais 'codigo' e 'situacao_audiencia'.
"""
from __future__ import annotations

import re
import unicodedata


def _base(texto):
    t = unicodedata.normalize('NFD', (texto or '').lower())
    return ''.join(c for c in t if unicodedata.category(c) != 'Mn')


VERSAO = 'explicacao-processual-v1'
MAX_LINHA_DO_TEMPO = 25

# (categoria, padrão no nome + complementos sem acento, rótulo, significado em linguagem simples, relevante)
# A ordem importa: o primeiro padrão que casar define a categoria.
CATALOGO = tuple((c, re.compile(p), r, s, rel) for c, p, r, s, rel in (
    ('audiencia_redesignada', r'audiencia.*\bredesignad|\bredesignad\w*.*audiencia', 'Audiência redesignada',
     'A audiência que estava marcada mudou de data ou horário.', True),
    ('audiencia_nao_realizada', r'audiencia.*\bnao.realizad|\bnao.realizad\w*.*audiencia', 'Audiência não realizada',
     'A audiência marcada não aconteceu.', True),
    ('audiencia_cancelada', r'audiencia.*\bcancelad|\bcancelad\w*.*audiencia', 'Audiência cancelada',
     'A audiência que estava marcada foi cancelada.', True),
    ('audiencia_realizada', r'audiencia.*\brealizad|\brealizad\w*.*audiencia', 'Audiência realizada',
     'A audiência aconteceu.', True),
    ('audiencia_designada', r'audiencia.*\bdesignad|\bdesignad\w*.*audiencia', 'Audiência designada',
     'Foi marcada uma audiência. A data do registro é o dia em que ela foi marcada, não necessariamente o dia da '
     'audiência.', True),
    ('audiencia', r'\baudiencia', 'Audiência', 'Registro relacionado a uma audiência.', True),
    ('julgamento_em_diligencia', r'julgamento em diligencia', 'Julgamento em diligência',
     'O julgamento foi adiado para que uma providência (diligência) seja cumprida antes.', True),
    ('efeito_recurso', r'efeito suspensivo', 'Efeito do recurso', 'Registro sobre o efeito de um recurso. "Sem efeito '
     'suspensivo" quer dizer que a decisão pode ser cumprida enquanto o recurso é julgado.', False),
    ('retomada', r'levantamento da suspens', 'Fim da suspensão', 'O processo voltou a andar depois de uma suspensão.', True),
    ('suspensao', r'\bsuspens|\bsobrest|a depender do julgamento|\bforca maior', 'Suspensão',
     'O andamento do processo foi suspenso por um tempo (por exemplo, à espera do julgamento de outra causa).', True),
    ('envio_conciliacao', r'\bcejusc|centros? de conciliac', 'Envio para conciliação',
     'O processo foi enviado a um centro de conciliação, para tentar um acordo entre as partes.', True),
    ('transito_em_julgado', r'transit\w* em julgado', 'Trânsito em julgado',
     'A decisão se tornou definitiva: não cabe mais recurso contra ela.', True),
    ('acordo', r'\bacordo\b|\btransacao\b', 'Acordo',
     'Registro de acordo entre as partes (por exemplo, a homologação do acordo pelo juiz).', True),
    ('alvara', r'\balvara', 'Alvará', 'Foi emitido um alvará, documento que autoriza, por exemplo, o saque de um valor '
     'depositado no processo.', True),
    ('execucao', r'\bexecuc|\bliquidac|\bpenhora|\bbloqueio|\bsisbajud|\bbacenjud|\bcalculo|\bcumprimento de sentenca',
     'Execução', 'Fase de cobrança: a Justiça calcula e busca garantir o pagamento do que foi decidido ou acordado.', True),
    ('pagamento', r'\bpagamento|\bdeposito', 'Pagamento ou depósito', 'Consta um registro de pagamento ou de depósito '
     'de valor no processo.', True),
    ('acordao', r'\bacordao|\bprovimento|\bnao.provimento', 'Julgamento do recurso',
     'O tribunal julgou um recurso (decisão de um grupo de juízes, chamada acórdão).', True),
    ('embargos_julgados', r'acolhimento.*embargos', 'Julgamento de embargos de declaração',
     'O juiz respondeu aos embargos de declaração, um pedido para esclarecer ou corrigir uma decisão.', True),
    ('recurso', r'\brecurso|\bagravo|\bembargos|\binterposi', 'Recurso',
     'Uma das partes pediu que outra instância (ou o próprio juízo) revisasse uma decisão.', True),
    ('remessa', r'\bremessa|\bremetid|\benvio dos autos', 'Remessa',
     'O processo foi enviado a outro órgão, por exemplo a um tribunal para julgar um recurso.', True),
    ('sentenca', r'\bsentenc|\bprocedencia|\bimprocedencia|\bresolucao do merito|\bextincao|\bprescricao'
                 r'|\bausencia de pressupostos|\bsumarissimo \(art',
     'Sentença', 'O juiz julgou o pedido do processo (sentença).', True),
    ('desarquivamento', r'\bdesarquiv', 'Desarquivamento', 'O processo, que estava arquivado, voltou a tramitar.', True),
    ('arquivamento', r'\barquiv|^(definitivo|provisorio)\b', 'Arquivamento',
     'O processo foi arquivado (guardado). "Definitivo" indica encerramento; "provisório" indica pausa.', True),
    ('baixa', r'\bbaixa\b', 'Baixa', 'O processo deixou de constar como em andamento naquele órgão.', True),
    ('pericia', r'\bperici|\bperito|\blaudo', 'Perícia', 'Registro sobre perícia (exame técnico feito por um perito).', True),
    ('redistribuicao', r'\bredistribu', 'Redistribuição', 'O processo passou para outro órgão julgador.', True),
    ('distribuicao', r'\bdistribu', 'Distribuição', 'O processo foi registrado e enviado ao órgão que vai julgá-lo.', True),
    ('conclusao', r'\bconclus', 'Conclusão', 'O processo foi enviado ao juiz para ele analisar e decidir o próximo '
     'passo. "Conclusão" não quer dizer que o processo terminou.', False),
    ('incompetencia', r'\bincompetencia', 'Incompetência', 'O juízo declarou que não é o competente para julgar o caso; '
     'o processo costuma ser enviado a outro órgão.', True),
    ('gratuidade', r'\bgratuidade', 'Justiça gratuita', 'Registro sobre o pedido de justiça gratuita (dispensa de pagar '
     'as custas do processo).', False),
    ('decisao', r'\bdecis|\bsaneamento|\btutela|\bliminar|\bconcess|\bindeferi|\bdeferi', 'Decisão',
     'O juiz decidiu uma questão do processo (não necessariamente o pedido principal).', False),
    ('ato_ordinatorio', r'ato ordinatorio', 'Ato ordinatório', 'Ato de rotina da secretaria da vara para dar andamento ao '
     'processo, sem decisão do juiz.', False),
    ('juizo_digital', r'juizo 100% digital', 'Juízo 100% Digital', 'Registro sobre a tramitação no Juízo 100% Digital, em '
     'que os atos acontecem por meio eletrônico.', False),
    ('retificacao', r'\bretificac', 'Correção de registro', 'Correção de um dado ou de um registro do processo.', False),
    ('despacho', r'\bdespacho|\bmero expediente', 'Despacho',
     'O juiz deu uma ordem de andamento, como pedir uma manifestação ou marcar um prazo.', False),
    ('juntada', r'\bjuntad|\bpeticao', 'Juntada', 'Um documento, como uma petição de uma das partes, foi anexado ao '
     'processo.', False),
    ('publicacao', r'\bpublicac|\bdisponibiliz|\bdiario', 'Publicação',
     'Um ato do processo foi publicado no Diário de Justiça, o que costuma abrir prazos.', False),
    ('comunicacao', r'\bintimac|\bnotificac|\bcitac|\bexpedic|\bmandado|\boficio|\bcarta\b', 'Comunicação',
     'Uma parte, um advogado ou outro órgão foi avisado oficialmente de um ato do processo.', False),
    ('prazo', r'\bdecurso|\bprazo', 'Prazo', 'Registro sobre um prazo do processo (por exemplo, o fim de um prazo).', False),
    ('recebimento', r'\brecebid|\brecebimento', 'Recebimento', 'O órgão recebeu o processo ou um documento.', False),
))
SEM_CATALOGO = ('outro', 'Movimentação', 'Não há explicação cadastrada para este nome. Ele aparece como o tribunal '
                'registrou.', False)

# Resultado só quando o nome da movimentação o diz.
RESULTADOS = (
    (re.compile(r'procedencia em parte|procedente em parte'), 'o pedido foi julgado procedente em parte (parte do que '
     'foi pedido foi aceita)'),
    (re.compile(r'improcedencia|improcedente'), 'o pedido foi julgado improcedente (o que foi pedido não foi aceito)'),
    (re.compile(r'procedencia|procedente'), 'o pedido foi julgado procedente (o que foi pedido foi aceito)'),
    (re.compile(r'sem resolucao do merito|ausencia de pressupostos|sumarissimo \(art'),
     'o processo foi encerrado sem julgar o pedido, por uma questão processual'),
    (re.compile(r'prescricao intercorrente'), 'a cobrança foi encerrada por prescrição intercorrente (o processo ficou '
     'parado por tempo demais)'),
    (re.compile(r'acolhimento em parte'), 'os embargos foram aceitos em parte'),
    (re.compile(r'nao.acolhimento'), 'os embargos não foram aceitos'),
    (re.compile(r'\bacolhimento'), 'os embargos foram aceitos'),
    (re.compile(r'provimento em parte'), 'o recurso foi aceito em parte'),
    (re.compile(r'nao.provimento'), 'o recurso não foi aceito'),
    (re.compile(r'\bprovimento'), 'o recurso foi aceito'),
)
NAO_PERMITEM = (
    'O conteúdo das decisões: fundamentos, o que exatamente foi concedido e valores. Para isso é preciso ler a '
    'decisão nos autos.',
    'Quem são as partes e os advogados.',
    'Prazos futuros ou quando o processo vai terminar.',
)
DATA = re.compile(r'\b\d{2}/\d{2}/\d{4}\b')
DATA_ISO = re.compile(r'\b(\d{4})-(\d{2})-(\d{2})\b')


# Audiências (TPU 970 e filhas): na Justiça do Trabalho o nome traz o tipo ("de Instrução", "Inicial", "de
# Julgamento", "de Conciliação") e a situação vem no complemento situacao_da_audiencia (amostra real do TRT-2).
AUDIENCIA_CODIGOS = frozenset({970, *range(12740, 12757)})


def eh_audiencia(movimentacao):
    return bool(movimentacao.get('situacao_audiencia') or movimentacao.get('codigo') in AUDIENCIA_CODIGOS
                or 'audiencia' in _base(movimentacao.get('nome') or ''))


def tipo_audiencia(movimentacao):
    """'de instrução', 'inicial'… a partir do nome; None quando o nome já é "Audiência…"."""
    nome = (movimentacao.get('nome') or '').strip()
    if not nome or 'audiencia' in _base(nome):
        return None
    return nome.lower()


def classificar(movimentacao):
    """(categoria, rótulo, significado, relevante). Fora das audiências, a categoria sai só do nome: complementos
    como em "Conclusão (para julgamento)" mudariam o sentido. Nas audiências, a situação vem dos complementos."""
    nome = _base(movimentacao.get('nome') or '')
    if eh_audiencia(movimentacao):
        texto = _base(' '.join(['audiencia', nome, movimentacao.get('situacao_audiencia') or '',
                                *movimentacao.get('complementos', [])]))
        tipo = tipo_audiencia(movimentacao)
        for categoria, padrao, rotulo, significado, relevante in CATALOGO:
            if categoria.startswith('audiencia') and padrao.search(texto):
                if tipo:
                    rotulo = rotulo.replace('Audiência', f'Audiência {tipo}', 1)
                return categoria, rotulo, significado, relevante
    for categoria, padrao, rotulo, significado, relevante in CATALOGO:
        if not categoria.startswith('audiencia') and padrao.search(nome):
            return categoria, rotulo, significado, relevante
    return SEM_CATALOGO


def _resultado(movimentacao):
    texto = _base(' '.join([movimentacao.get('nome') or '', *movimentacao.get('complementos', [])]))
    return next((frase for padrao, frase in RESULTADOS if padrao.search(texto)), None)


def _datas_nos_complementos(movimentacao):
    texto = ' '.join(movimentacao.get('complementos') or [])
    datas = DATA.findall(texto) + [f'{d}/{m}/{a}' for a, m, d in DATA_ISO.findall(texto)]
    return list(dict.fromkeys(datas))


def _nome_completo(m):
    complementos = [c for c in m.get('complementos') or [] if _base(c) not in _base(m['nome'])]
    return m['nome'] + (f' ({", ".join(complementos)})' if complementos else '')


def _afirmacao(texto, *movs):
    return {'texto': texto, 'refs': [m['id'] for m in movs]}


def analisar(historico, limitacoes=()):
    """Explicação por regras. `historico`: movimentações da mais recente para a mais antiga, com 'id'."""
    cronologico = list(reversed(historico))
    for m in cronologico:
        m['categoria'], m['rotulo'], m['significado'], m['relevante'] = classificar(m)
    por_categoria: dict[str, list] = {}
    for m in cronologico:
        por_categoria.setdefault(m['categoria'], []).append(m)

    def ultima_de(*categorias):
        candidatas = [m for c in categorias for m in por_categoria.get(c, [])]
        return max(candidatas, key=cronologico.index) if candidatas else None

    # última movimentação
    u = cronologico[-1]
    ultima = {'id': u['id'], 'data_exibicao': u['data_exibicao'], 'nome': u['nome'], 'complementos': u['complementos'],
              'categoria': u['categoria'], 'significado': u['significado']}
    resultado = _resultado(u) if u['categoria'] in ('sentenca', 'acordao', 'embargos_julgados') else None
    if resultado:
        ultima['significado'] += f' Pelo nome do registro, {resultado}.'

    # linha do tempo (relevantes, da mais antiga para a mais recente; se forem muitas, ficam a primeira e as últimas)
    relevantes = [m for m in cronologico if m['relevante']]
    if len(relevantes) > MAX_LINHA_DO_TEMPO:
        relevantes = relevantes[:1] + relevantes[-(MAX_LINHA_DO_TEMPO - 1):]
    linha = [{'id': m['id'], 'data_exibicao': m['data_exibicao'], 'nome': _nome_completo(m), 'rotulo': m['rotulo'],
              'categoria': m['categoria'], 'significado': m['significado']} for m in relevantes]

    # relações entre movimentações
    relacoes = []
    designadas: dict[str, dict] = {}                       # tipo da audiência → registro que a marcou (ou remarcou) por último
    for m in cronologico:
        c = m['categoria']
        if not c.startswith('audiencia'):
            continue
        tipo = tipo_audiencia(m) or ''
        qual = f'audiência {tipo}'.strip()
        anterior = designadas.get(tipo)
        if c == 'audiencia_designada':
            designadas[tipo] = m
        elif anterior is None:
            continue
        elif c == 'audiencia_redesignada':
            datas = _datas_nos_complementos(m)
            nova = (f' A nova data informada é {datas[0]}.' if datas
                    else ' A nova data não consta dos dados do DataJud; ela aparece nos autos ou no site do tribunal.')
            relacoes.append(_afirmacao(f'A {qual} marcada no registro de {anterior["data_exibicao"]} teve o agendamento '
                                       f'alterado (registro de {m["data_exibicao"]}).{nova}', anterior, m))
            designadas[tipo] = m
        elif c == 'audiencia_realizada':
            relacoes.append(_afirmacao(f'A {qual} marcada no registro de {anterior["data_exibicao"]} foi realizada '
                                       f'(registro de {m["data_exibicao"]}).', anterior, m))
            del designadas[tipo]
        elif c in ('audiencia_cancelada', 'audiencia_nao_realizada'):
            verbo = 'foi cancelada' if c == 'audiencia_cancelada' else 'não foi realizada'
            relacoes.append(_afirmacao(f'A {qual} marcada no registro de {anterior["data_exibicao"]} {verbo} '
                                       f'(registro de {m["data_exibicao"]}).', anterior, m))
            del designadas[tipo]
    for tipo, pendente in designadas.items():
        datas = _datas_nos_complementos(pendente)
        quando = f' para {datas[0]}' if datas else ''
        qual = f'audiência {tipo}'.strip()
        relacoes.append(_afirmacao(f'Há uma {qual} marcada{quando} (registro de {pendente["data_exibicao"]}) sem registro '
                                   'posterior de realização, cancelamento ou mudança de data.'
                                   + ('' if datas else ' A data da audiência não consta dos dados.'), pendente))
    sentenca, recurso = ultima_de('sentenca'), ultima_de('recurso')
    if sentenca and recurso and cronologico.index(recurso) > cronologico.index(sentenca):
        relacoes.append(_afirmacao(f'Depois da sentença ({sentenca["data_exibicao"]}), houve registro de recurso '
                                   f'({recurso["data_exibicao"]}).', sentenca, recurso))
    remessa = ultima_de('remessa')
    if recurso and remessa and cronologico.index(remessa) > cronologico.index(recurso):
        relacoes.append(_afirmacao(f'Depois do recurso, o processo foi enviado a outro órgão em {remessa["data_exibicao"]}, '
                                   'o que costuma acontecer para o julgamento do recurso.', recurso, remessa))
    arquivo, desarquivo = ultima_de('arquivamento', 'baixa'), ultima_de('desarquivamento')
    if arquivo and desarquivo and cronologico.index(desarquivo) > cronologico.index(arquivo):
        relacoes.append(_afirmacao(f'O processo foi arquivado ({arquivo["data_exibicao"]}) e depois desarquivado '
                                   f'({desarquivo["data_exibicao"]}).', arquivo, desarquivo))

    # o que os dados permitem concluir
    permitem = []
    if sentenca:
        r = _resultado(sentenca)
        texto = f'Houve uma sentença: registro "{_nome_completo(sentenca)}" em {sentenca["data_exibicao"]}.'
        texto += (f' Pelo nome do registro, {r}. Para saber o que exatamente foi decidido, valores e fundamentos, é '
                  'preciso ler a sentença.' if r else
                  ' Para saber o resultado ou os fundamentos, é preciso o conteúdo da decisão, que o DataJud não traz.')
        permitem.append(_afirmacao(texto, sentenca))
    acordo = ultima_de('acordo')
    if acordo:
        permitem.append(_afirmacao(f'Consta registro de acordo ("{_nome_completo(acordo)}", {acordo["data_exibicao"]}). Os '
                                   'termos do acordo não aparecem nos dados.', acordo))
    acordao = ultima_de('acordao')
    if acordao:
        r = _resultado(acordao)
        permitem.append(_afirmacao(f'Um recurso foi julgado ("{_nome_completo(acordao)}", {acordao["data_exibicao"]}).'
                                   + (f' Pelo nome do registro, {r}.' if r else ''), acordao))
    if recurso and not (acordao and cronologico.index(acordao) > cronologico.index(recurso)):
        permitem.append(_afirmacao(f'Há registro de recurso ({recurso["data_exibicao"]}) sem registro posterior do '
                                   'julgamento desse recurso nos dados.', recurso))
    transito = ultima_de('transito_em_julgado')
    if transito:
        permitem.append(_afirmacao(f'A decisão se tornou definitiva (trânsito em julgado em {transito["data_exibicao"]}).',
                                   transito))
    execucao = ultima_de('execucao', 'alvara', 'pagamento')
    if execucao:
        permitem.append(_afirmacao(f'O processo tem registros da fase de cobrança ou de pagamento; o mais recente é '
                                   f'"{_nome_completo(execucao)}" ({execucao["data_exibicao"]}).', execucao))
    if u['categoria'] in ('arquivamento', 'baixa'):
        permitem.append(_afirmacao(f'O registro mais recente é de {u["rotulo"].lower()} ({u["data_exibicao"]}): o processo '
                                   'não aparece como em andamento.', u))
    elif u['categoria'] == 'conclusao':
        permitem.append(_afirmacao(f'O registro mais recente é uma conclusão ({u["data_exibicao"]}): o processo foi enviado '
                                   'ao juiz e aguarda uma providência dele.', u))
    if not sentenca and not acordo:
        aviso = ' entre as movimentações retornadas'
        if any('no máximo' in lim for lim in limitacoes):
            aviso += ' (o histórico pode estar incompleto)'
        permitem.append({'texto': f'Não consta sentença nem acordo{aviso}.', 'refs': []})

    nao_permitem = list(NAO_PERMITEM)
    if any(m['categoria'].startswith('audiencia') for m in cronologico):
        nao_permitem.insert(1, 'A data em que uma audiência vai acontecer, salvo quando ela aparece no próprio registro.')

    recentes = _decisao_recente(cronologico, ultima_de)
    resumo = _resumo_por_regras(ultima, linha, permitem, len(cronologico), recentes)
    return {'versao': VERSAO, 'origem_resumo': 'regras', 'resumo': resumo, 'ultima': ultima, 'linha_do_tempo': linha,
            'decisao_recente': recentes,
            'relacoes': relacoes, 'permitem_concluir': permitem, 'nao_permitem_concluir': nao_permitem,
            'total_movimentacoes': len(cronologico)}


def _decisao_recente(cronologico, ultima_de):
    """A decisão mais recente e a publicação que veio depois dela: é o que costuma importar para quem acompanha o
    processo (o DataJud não traz o conteúdo, mas mostra que houve decisão e quando foi publicada)."""
    decisao = ultima_de('decisao', 'sentenca', 'acordao', 'embargos_julgados')
    if decisao is None:
        return []
    frases = []
    if decisao['categoria'] == 'decisao':   # sentença, acórdão e embargos já têm frase própria em "permitem"
        frases.append(_afirmacao(f'Em {decisao["data_exibicao"]}, o juiz registrou uma decisão ("{_nome_completo(decisao)}"). '
                                 'O DataJud não informa o que foi decidido: isso está no texto da decisão, nos autos.',
                                 decisao))
    depois = cronologico[cronologico.index(decisao) + 1:]
    publicacao = next((m for m in depois if m['categoria'] == 'publicacao'), None)
    if publicacao:
        frases.append(_afirmacao(f'A decisão de {decisao["data_exibicao"]} foi publicada no Diário de Justiça em '
                                 f'{publicacao["data_exibicao"]}. Em geral, a publicação abre prazo para as partes se '
                                 'manifestarem ou recorrerem; confira o prazo com o advogado do processo.',
                                 decisao, publicacao))
    return frases


def _resumo_por_regras(ultima, linha, permitem, total, recentes=()):
    quantas = f'{total} movimentação' if total == 1 else f'{total} movimentações'
    frases = [{'texto': f'O DataJud trouxe {quantas}. A mais recente é "{ultima["nome"]}", em '
                        f'{ultima["data_exibicao"]}: {ultima["significado"][0].lower()}{ultima["significado"][1:]}',
               'refs': [ultima['id']]}]
    frases.extend(recentes)
    primeira = next((x for x in linha if x['categoria'] == 'distribuicao'), None)
    if primeira:
        frases.append({'texto': f'O processo foi distribuído em {primeira["data_exibicao"]}.', 'refs': [primeira['id']]})
    frases.extend([a for a in permitem if a['refs']][:2])    # o resto está nas seções abaixo do resumo
    return frases


# --- o que é o processo (classe e assuntos do DataJud) ---------------------------------------------------------------
# (padrão na classe ou no assunto, sem acento; explicação geral). A primeira que casar vale; informação geral, não do caso.
CLASSES = tuple((re.compile(p), t) for p, t in (
    (r'cumprimento de sentenca', 'É a fase de cobrança de uma decisão que já foi tomada (uma sentença ou um acordo): '
     'a Justiça calcula os valores devidos e busca o pagamento. Os pedidos em si já foram julgados antes.'),
    (r'agravo de peticao', 'É um recurso contra uma decisão do juiz na fase de cobrança (execução), julgado pelo TRT '
     '(art. 897, "a", da CLT).'),
    (r'agravo de instrumento', 'É um recurso contra a decisão que não deixou outro recurso seguir para o tribunal '
     '(art. 897, "b", da CLT).'),
    (r'recurso ordinario', 'É o recurso contra a sentença do juiz, julgado pelo TRT (art. 895 da CLT).'),
    (r'recurso de revista', 'É o recurso ao TST contra uma decisão do TRT, limitado a questões de interpretação da lei '
     '(art. 896 da CLT).'),
    (r'homologacao de transacao extrajudicial', 'É o pedido para o juiz confirmar um acordo feito fora da Justiça '
     'entre empregado e empregador (arts. 855-B a 855-E da CLT).'),
    (r'embargos de terceiro', 'É o pedido de quem não faz parte do processo para proteger um bem atingido pela '
     'cobrança, como numa penhora.'),
    (r'sumarissimo', 'É uma ação trabalhista no rito sumaríssimo: causas de até 40 salários mínimos, com tramitação '
     'mais rápida (art. 852-A da CLT).'),
    (r'acao trabalhista|reclamacao trabalhista|rito ordinario|rito sumario', 'É uma ação trabalhista: pede-se à Justiça '
     'do Trabalho que reconheça direitos ligados à relação de trabalho, como verbas da rescisão.'),
    (r'\bexecucao', 'É um processo de cobrança de um valor reconhecido em decisão ou em documento.'),
))
ASSUNTOS = tuple((re.compile(p), t) for p, t in (
    (r'execucao provisoria', 'Execução provisória é a cobrança que começa enquanto a decisão ainda pode mudar, porque '
     'cabe ou há recurso contra ela. A CLT permite a execução provisória até a penhora, que garante o valor (art. 899). '
     'Se houver recurso, ele aparece no processo principal, que esta consulta não mostra.'),
))
GRAUS = {'G1': '1º grau', 'G2': '2º grau', 'SUP': 'tribunal superior', 'TST': 'tribunal superior'}
FONTE_DADOS = 'DataJud · dados do processo (classe, órgão e assuntos)'


def identificar(instancias):
    """Frases sobre o que é o processo e por que ele existe, a partir de classe, órgão e assuntos de cada grau.
    `instancias`: dicts com 'grau', 'classe', 'orgao_julgador' e 'assuntos', do mais recente ao mais antigo."""
    frases, vistos = [], set()
    for inst in instancias:
        classe = inst.get('classe')
        if not classe or classe in vistos:
            continue
        vistos.add(classe)
        onde = ', '.join(x for x in (GRAUS.get(inst.get('grau') or '', inst.get('grau')), inst.get('orgao_julgador')) if x)
        assuntos = [a.strip() for a in inst.get('assuntos') or [] if a and a.strip()]
        texto = f'É um processo de "{classe}"' + (f' ({onde})' if onde else '')
        texto += f', sobre {", ".join(assuntos)}.' if assuntos else '.'
        explicacao = next((t for p, t in CLASSES if p.search(_base(classe))), None)
        if explicacao:
            texto += f' {explicacao}'
        frases.append({'texto': texto, 'refs': [], 'fonte': FONTE_DADOS})
        for p, t in ASSUNTOS:
            if any(p.search(_base(a)) for a in assuntos) and t not in {f['texto'] for f in frases}:
                frases.append({'texto': t, 'refs': [], 'fonte': FONTE_DADOS})
    return frases
