"""LEXAI_ANALISE_DIRETA (08/12): a Análise escreve para o público e a Comunicação não chama a LLM."""
from worker.evidencia.agentes import analise

from .test_comunicacao_reaproveita import _estado_com_explicacao


def test_v3_esta_entre_os_prompts_que_escrevem_para_o_publico():
    assert "analise/v3" in analise.PROMPTS_PARA_PUBLICO
    assert "analise/v2" not in analise.PROMPTS_PARA_PUBLICO


def test_comunicacao_nao_chama_a_llm_quando_a_analise_ja_escreveu_para_o_publico():
    from worker.evidencia.agentes.comunicacao import AgenteComunicacao

    from .fakes import LLMFalsa

    llm = LLMFalsa([])
    estado = _estado_com_explicacao([("O prazo é de dez dias.", "lei:477")])
    estado.explicacao = estado.explicacao.model_copy(update={"prompt_id": "analise/v3"})
    saida = AgenteComunicacao(llm).executar(estado)
    assert llm.chamadas == []
    assert [f.texto for f in estado.explicacao.frases] == ["O prazo é de dez dias."]
    assert saida.dados["prompt"] is None and saida.dados["reaproveitadas"] == 1


def test_modo_direto_manda_publico_e_glossario_e_pula_a_comunicacao(monkeypatch):
    from .fakes import sistema

    monkeypatch.setattr(analise, "PROMPT_ID", "analise/v3")
    frase = dict(texto="O empregador paga as verbas rescisórias em até dez dias após o fim do contrato.", trecho="T1")
    orq, llm, _ = sistema([[frase]])
    pedidos = {}
    original = llm.gerar

    def gerar(sistema_, usuario, formato):
        pedidos.setdefault(formato.__name__, []).append(usuario)
        return original(sistema_, usuario, formato)

    llm.gerar = gerar
    estado = orq.responder("Quais verbas recebo na demissão sem justa causa e em quanto tempo?")
    assert "ComunicacaoLLM" not in pedidos
    assert "PÚBLICO: leigo" in pedidos["ExplicacaoLLM"][0] and "GLOSSÁRIO:" in pedidos["ExplicacaoLLM"][0]
    assert [f.texto for f in estado.resposta.frases] == [frase["texto"]]
