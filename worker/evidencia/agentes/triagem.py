from __future__ import annotations

from dataclasses import replace

from contratos.agentes import DecisaoTriagem, EstadoTarefa
from worker.evidencia import guardas
from worker.evidencia.explicador import RESPOSTAS_FIXAS

from .base import Agente, Saida


class AgenteTriagem(Agente):
    nome = "triagem"
    responsabilidade = ("Guarda de entrada: classifica a intenção da pergunta, mascara dados pessoais e desvia "
                        "pedidos fora do escopo ou de consulta individual, com encaminhamento e sem chamar a LLM.")

    def executar(self, estado: EstadoTarefa) -> Saida:
        r = guardas.verificar_entrada(estado.pergunta)
        if r.acao == "consulta_individual" and estado.documento is not None and estado.documento.trechos:
            # "O que o juiz decidiu sobre a multa do 477?" sem documento é consulta ao processo, que o app não vê.
            # Com o documento enviado, a resposta está no texto dele: segue para a Pesquisa, que busca primeiro nos
            # trechos da pessoa, e cada frase continua precisando de trecho e passando pelo verificador.
            # Conselho ("devo recorrer?") e previsão ("vou ganhar?") têm outras ações e continuam desviados.
            r = replace(r, acao="responder", sinais=[*r.sinais, "pergunta_sobre_documento_enviado"],
                        motivo="Pergunta sobre o documento que a pessoa enviou.")
        estado.triagem = DecisaoTriagem(acao=r.acao, pergunta_sanitizada=r.pergunta_sanitizada, sinais=r.sinais,
                                        motivo=r.motivo, resposta_fixa=RESPOSTAS_FIXAS.get(r.acao))
        estado.consulta = r.pergunta_sanitizada
        destino = "segue para a Pesquisa" if estado.triagem.segue_para_busca else "resposta fixa com encaminhamento"
        return Saida(f"ação '{r.acao}' ({r.motivo}) → {destino}",
                     dict(acao=r.acao, sinais=r.sinais, pergunta_sanitizada=r.pergunta_sanitizada))
