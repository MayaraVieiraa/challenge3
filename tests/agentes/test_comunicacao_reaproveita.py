"""Comunicação na rodada de correção: só as frases novas voltam à LLM (medição de tempo de 08/12)."""
from contratos import Explicacao, FraseGerada
from contratos.agentes import EstadoTarefa
from worker.evidencia.agentes.comunicacao import AgenteComunicacao
from worker.evidencia.agentes.triagem import AgenteTriagem

from .fakes import LLMFalsa


def _estado_com_explicacao(frases):
    estado = EstadoTarefa(tarefa_id="t1", pergunta="Qual o prazo das verbas rescisórias?", persona="leigo")
    AgenteTriagem().executar(estado)
    estado.explicacao = Explicacao(tarefa_id="t1", prompt_id="analise/v2", modelo_llm="falso",
                                   frases=[FraseGerada(ordem=i, texto=t, trecho_id=tid)
                                           for i, (t, tid) in enumerate(frases)])
    return estado


def test_comunicacao_so_readapta_as_frases_novas_na_mesma_tarefa():
    llm = LLMFalsa([], comunicacao=lambda o, t: f"Simples: {t}")
    agente = AgenteComunicacao(llm)
    estado = _estado_com_explicacao([("O prazo é de dez dias.", "lei:477"), ("O aviso é de trinta dias.", "lei:487")])
    agente.executar(estado)
    assert llm.ultimo_usuario["ComunicacaoLLM"].count("\n0. ") + llm.ultimo_usuario["ComunicacaoLLM"].count("\n1. ") == 2

    # Validação devolveu a frase 1: a Análise mantém a 0 e reescreve a 1
    estado.explicacao = Explicacao(tarefa_id="t1", prompt_id="analise/v2", modelo_llm="falso", frases=[
        FraseGerada(ordem=0, texto="O prazo é de dez dias.", trecho_id="lei:477"),
        FraseGerada(ordem=1, texto="O aviso prévio é de trinta dias.", trecho_id="lei:487")])
    saida = agente.executar(estado)
    pedido = llm.ultimo_usuario["ComunicacaoLLM"]
    assert "dez dias" not in pedido and "aviso prévio" in pedido  # só a frase nova foi à LLM
    assert [f.texto for f in estado.explicacao.frases] == ["Simples: O prazo é de dez dias.",
                                                           "Simples: O aviso prévio é de trinta dias."]
    assert saida.dados["reaproveitadas"] == 1


def test_comunicacao_sem_frase_nova_nao_chama_a_llm():
    llm = LLMFalsa([])
    agente = AgenteComunicacao(llm)
    estado = _estado_com_explicacao([("O prazo é de dez dias.", "lei:477")])
    agente.executar(estado)
    estado.explicacao = Explicacao(tarefa_id="t1", prompt_id="analise/v2", modelo_llm="falso",
                                   frases=[FraseGerada(ordem=0, texto="O prazo é de dez dias.", trecho_id="lei:477")])
    agente.executar(estado)
    assert llm.chamadas == ["ComunicacaoLLM"]


def test_comunicacao_nao_reaproveita_entre_tarefas_ou_publicos():
    llm = LLMFalsa([])
    agente = AgenteComunicacao(llm)
    agente.executar(_estado_com_explicacao([("O prazo é de dez dias.", "lei:477")]))
    outro = _estado_com_explicacao([("O prazo é de dez dias.", "lei:477")])
    outro.persona = "advogado"
    agente.executar(outro)
    assert llm.chamadas == ["ComunicacaoLLM", "ComunicacaoLLM"]


def test_segunda_rodada_so_a_frase_reprovada_vai_a_llm():
    from .fakes import sistema

    boa = dict(texto="O empregador paga as verbas rescisórias em até dez dias após o fim do contrato.", trecho="T1")
    ruim = dict(texto="O prazo para pagar é de vinte dias.", trecho="T1")
    corrigida = dict(texto="O aviso prévio tem antecedência mínima de trinta dias.", trecho="T2")
    orq, llm, _ = sistema([[boa, ruim], [corrigida]])
    pedidos_com = []
    original = llm.gerar

    def gerar(sistema_, usuario, formato):
        if formato.__name__ == "ComunicacaoLLM":
            pedidos_com.append(usuario)
        return original(sistema_, usuario, formato)

    llm.gerar = gerar
    estado = orq.responder("Quais verbas recebo na demissão sem justa causa e em quanto tempo?")
    assert len(pedidos_com) == 2
    assert "dez dias" not in pedidos_com[1] and "trinta dias" in pedidos_com[1]  # a aprovada não volta à LLM
    assert [f.texto for f in estado.resposta.frases] == [
        "Em palavras simples: O empregador paga as verbas rescisórias em até dez dias após o fim do contrato.",
        "Em palavras simples: O aviso prévio tem antecedência mínima de trinta dias."]


def test_analise_nao_entrega_a_mesma_frase_duas_vezes():
    from .fakes import sistema

    boa = dict(texto="O empregador paga as verbas rescisórias em até dez dias após o fim do contrato.", trecho="T1")
    repetida = dict(texto="O empregador  paga as verbas rescisórias em até dez dias após o fim do contrato.", trecho="T1")
    orq, _, _ = sistema([[boa, repetida]])
    estado = orq.responder("Quais verbas recebo na demissão sem justa causa e em quanto tempo?")
    assert len(estado.resposta.frases) == 1
