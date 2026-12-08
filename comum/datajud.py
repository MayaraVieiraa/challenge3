"""Interpretação da API pública do DataJud (CNJ), usada pelo backend e pelo MCP. Sem rede: cada um tem o seu cliente.

Consulta só por número, só Justiça do Trabalho e só devolve campos processuais: classe, órgão, assuntos, datas e
movimentos. Processo marcado com sigilo não é devolvido. Os nomes dos campos da resposta ainda não foram conferidos
contra a API real: campo ausente fica vazio.
"""
from __future__ import annotations

import re

from pydantic import BaseModel, Field

URL = "https://api-publica.datajud.cnj.jus.br"
# O termo de uso v1.1 fala em 120 requisições por minuto (a versão vigente não foi conferida).
INTERVALO_S = 0.5
AVISO = ("Dados da base pública do DataJud (CNJ), que pode estar atrasada ou incompleta e não traz o teor das "
         "decisões. Não use para contar prazo: confirme no site do tribunal ou com um profissional.")
SEM_CHAVE = ("Falta a variável DATAJUD_API_KEY com a chave pública do DataJud "
             "(https://datajud-wiki.cnj.jus.br/api-publica/acesso).")


class ConsultaRecusada(ValueError):
    def __init__(self, mensagem: str, status: int = 422):
        super().__init__(mensagem)
        self.status = status


class Movimento(BaseModel):
    data: str | None = None
    nome: str
    complementos: list[str] = Field(default_factory=list)
    rotulo: str | None = Field(default=None, description="tipo do andamento pelo catálogo de regras")
    significado: str | None = Field(default=None, description="o que o andamento quer dizer, em linguagem simples")


class Instancia(BaseModel):
    grau: str | None = None
    classe: str | None = None
    orgao_julgador: str | None = None
    assuntos: list[str] = Field(default_factory=list)
    ajuizamento: str | None = None
    atualizado_em: str | None = None
    total_movimentos: int = 0
    movimentos: list[Movimento] = Field(default_factory=list, description="do mais recente para o mais antigo")


class Processo(BaseModel):
    numero: str
    tribunal: str
    encontrado: bool
    instancias: list[Instancia] = Field(default_factory=list)
    avisos: list[str] = Field(default_factory=list)
    explicacao: dict | None = Field(default=None, description="explicação por regras das movimentações "
                                    "(comum.explicacao_processual); None sem movimentações")


def interpretar_numero(numero: str) -> tuple[str, str]:
    """(20 dígitos, apelido do tribunal). Confere o formato do CNJ (Resolução 65/2008) e o dígito verificador."""
    if not re.fullmatch(r"[\d.\-\s]+", numero):
        raise ConsultaRecusada("Informe só o número do processo, no formato 0000000-00.0000.5.00.0000.")
    d = re.sub(r"\D", "", numero)
    if len(d) != 20:
        raise ConsultaRecusada("O número do processo tem 20 dígitos.")
    sequencial, verificador, ano, justica, tribunal, origem = d[:7], d[7:9], d[9:13], d[13], d[14:16], d[16:]
    if int(sequencial + ano + justica + tribunal + origem + verificador) % 97 != 1:
        raise ConsultaRecusada("O dígito verificador não confere: revise o número.")
    if justica != "5" or int(tribunal) > 24:
        raise ConsultaRecusada("O Lexai só consulta processos da Justiça do Trabalho.")
    return d, "tst" if tribunal == "00" else f"trt{int(tribunal)}"


def _nome(valor) -> str | None:
    return valor.get("nome") if isinstance(valor, dict) else None


def _instancia(fonte: dict, maximo: int) -> Instancia:
    movimentos = sorted((m for m in fonte.get("movimentos") or [] if m.get("nome")),
                        key=lambda m: m.get("dataHora") or "", reverse=True)
    assuntos = [a for item in fonte.get("assuntos") or [] for a in (item if isinstance(item, list) else [item])]
    return Instancia(
        grau=fonte.get("grau"), classe=_nome(fonte.get("classe")), orgao_julgador=_nome(fonte.get("orgaoJulgador")),
        assuntos=[n for a in assuntos if (n := _nome(a))], ajuizamento=fonte.get("dataAjuizamento"),
        atualizado_em=fonte.get("dataHoraUltimaAtualizacao"), total_movimentos=len(movimentos),
        movimentos=[_movimento(m) for m in movimentos[:maximo]])


def _movimento(m: dict) -> Movimento:
    """Andamento com o significado do catálogo de regras (o botão "Explicar" da tela responde na hora, sem LLM)."""
    from comum.explicacao_processual import classificar

    complementos = [n for c in m.get("complementosTabelados") or [] if (n := _nome(c))]
    _, rotulo, significado, _ = classificar({"nome": m["nome"], "complementos": complementos, "codigo": m.get("codigo")})
    return Movimento(data=m.get("dataHora"), nome=m["nome"], complementos=complementos, rotulo=rotulo,
                     significado=significado)


def corpo_busca(digitos: str) -> dict:
    return {"size": 10, "query": {"match": {"numeroProcesso": digitos}}}


def conferir_status(status: int) -> None:
    if status in (401, 403):
        raise ConsultaRecusada("O DataJud recusou a chave. Confira a chave vigente na wiki do CNJ.", 502)
    if status == 429:
        raise ConsultaRecusada("O DataJud recusou por excesso de requisições (429). Espere alguns minutos.", 429)
    if status >= 400:
        raise ConsultaRecusada(f"O DataJud respondeu com erro ({status}). Tente de novo mais tarde.", 502)


def montar(digitos: str, tribunal: str, resposta: dict, maximo_movimentos: int) -> Processo:
    try:
        achados = [h["_source"] for h in resposta["hits"]["hits"]]
    except (KeyError, TypeError) as e:
        raise ConsultaRecusada("O DataJud devolveu uma resposta em formato inesperado.", 502) from e
    achados = [f for f in achados if f.get("numeroProcesso") == digitos]
    publicos = [f for f in achados if not f.get("nivelSigilo")]
    avisos = [AVISO]
    if len(publicos) < len(achados):
        avisos.append("Há registro com sigilo, que não é exibido.")
    if not achados:
        avisos.append("Nada encontrado. Isso não significa que o processo não exista.")
    instancias = [_instancia(f, max(1, min(maximo_movimentos, 100))) for f in publicos]
    formatado = f"{digitos[:7]}-{digitos[7:9]}.{digitos[9:13]}.{digitos[13]}.{digitos[14:16]}.{digitos[16:]}"
    return Processo(numero=formatado, tribunal=tribunal.upper(), encontrado=bool(publicos), instancias=instancias,
                    avisos=avisos, explicacao=explicar(instancias))


def _data_exibicao(data: str | None) -> str | None:
    """'2024-05-10T13:00:00.000Z' ou '20240510130000' → '10/05/2024'; None se não der para ler."""
    d = re.sub(r"\D", "", data or "")[:8]
    return f"{d[6:8]}/{d[4:6]}/{d[:4]}" if len(d) == 8 else None


def explicar(instancias: list[Instancia]) -> dict | None:
    """O que as movimentações dizem, em linguagem simples, sem LLM (decisão da tela "Meu processo", 08/12/2026).
    Junta os graus, da mais recente para a mais antiga; M1 é a mais antiga, para as referências baterem com a lista."""
    from comum.explicacao_processual import analisar, identificar

    itens = [(m.data or "", m, i.grau) for i in instancias for m in i.movimentos if _data_exibicao(m.data)]
    if not itens:
        return None
    itens.sort(key=lambda t: re.sub(r"\D", "", t[0]), reverse=True)
    historico = [{"id": f"M{len(itens) - n}", "data": data, "data_exibicao": _data_exibicao(data), "nome": m.nome,
                  "complementos": list(m.complementos), "grau": grau} for n, (data, m, grau) in enumerate(itens)]
    limitacoes = ["no máximo 100 movimentações por grau"] if any(i.total_movimentos > len(i.movimentos)
                                                                   for i in instancias) else []
    explicacao = analisar(historico, limitacoes)
    # O que é o processo e por que ele existe vem antes dos andamentos (pedido da usuária, 08/12/2026).
    explicacao['identificacao'] = identificar([i.model_dump() for i in instancias])
    explicacao['resumo'] = explicacao['identificacao'] + explicacao['resumo']
    # Toda movimentação citada por uma frase, para a tela mostrar a fonte (a linha do tempo leva só as relevantes).
    refs = {r for chave in ('resumo', 'relacoes', 'permitem_concluir', 'decisao_recente')
            for a in explicacao.get(chave) or [] for r in a.get('refs') or []}
    explicacao['citadas'] = {m['id']: {'id': m['id'], 'nome': m['nome'], 'data_exibicao': m['data_exibicao']}
                             for m in historico if m['id'] in refs}
    return explicacao
