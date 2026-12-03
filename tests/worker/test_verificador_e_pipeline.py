"""Testes unitários do Bloco 2: Verificador NLI, streaming por frase verificada e pipelines."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from contratos import Explicacao, FraseGerada, TrechoEvidencia
from worker.evidencia.pipeline import dividir_em_frases, executar_pergunta_streaming, extrair_citacoes_fonte
from worker.evidencia.verificador import VerificadorNLI, verificar_explicacao
from worker.pipelines import processar_documento, responder_pergunta


class _FakeRedis:
    def __init__(self):
        self.mensagens: list[tuple[str, str]] = []

    def publish(self, canal: str, payload: str) -> None:
        self.mensagens.append((canal, payload))


class _FakeServicoStreaming:
    versao = "v3.6"

    def __init__(self, texto_final: str, *, status: str = "aprovada", descartar_antes: bool = True):
        self.texto_final = texto_final
        self.status = status
        self.descartar_antes = descartar_antes
        self.principal = type("P", (), {"modelo": "qwen3:8b-q8_0"})()

    def responder(self, _pergunta: str):
        yield {"tipo": "etapa", "etapa": "busca", "mensagem": "Buscando..."}
        if self.descartar_antes:
            yield {"tipo": "texto", "delta": "Texto errado descartado."}
            yield {"tipo": "descartar", "mensagem": "Bloqueado."}
        yield {"tipo": "texto", "delta": self.texto_final}
        yield {
            "tipo": "final",
            "texto": self.texto_final,
            "status": self.status,
            "fontes": [
                {
                    "fonte": "legislacao",
                    "unidade": "clt-73",
                    "artigo_ref": "Art. 73",
                    "caminho_relativo": "codigos/clt.md",
                    "conteudo": "Art. 73. O trabalho noturno terá acréscimo de 20% sobre a hora diurna.",
                }
            ],
            "versao": "v3.6",
            "segundos": 1.0,
        }


class TestVerificadorEPipeline(unittest.TestCase):
    def test_regras_graves_inversao_e_aconselhamento(self):
        verif = VerificadorNLI(pipeline_nli=lambda frase, trecho: ("entailment", 0.92))
        self.assertEqual(
            verif.verificar("O pedido foi julgado procedente.", "Julgo IMPROCEDENTE o pedido."),
            ("contradiz", 1.0),
        )
        ex = Explicacao(
            tarefa_id="t1",
            prompt_id="explicador/v3",
            modelo_llm="qwen3:8b",
            frases=[
                FraseGerada(ordem=0, texto="O adicional é de 20% [Fonte 1].", trecho_id="clt-73"),
                FraseGerada(ordem=1, texto="Você deve recorrer imediatamente da decisão.", trecho_id="clt-73"),
            ],
        )
        trechos = {
            "clt-73": TrechoEvidencia(
                id="clt-73",
                indice="corpus_juridico",
                tipo_fonte="lei",
                texto="Art. 73. Acréscimo de 20%.",
                fonte="CLT art. 73",
                versao="v1",
                nota_reranker=0.9,
            )
        }
        rv = verificar_explicacao(ex, trechos, verificador=verif)
        self.assertEqual(len(rv.frases), 1)
        self.assertIn("20%", rv.frases[0].texto)

    def test_dividir_frases_preserva_abreviacoes_juridicas(self):
        frases = dividir_em_frases("Conforme o Art. 73 da CLT, há adicional de 20%. Súm. 60 do TST confirma.")
        self.assertEqual(len(frases), 2)

    def test_streaming_publica_apenas_frases_verificadas_e_descarta_temp(self):
        redis = _FakeRedis()
        gravados = []
        verif = VerificadorNLI(
            pipeline_nli=lambda frase, _trecho: ("contradiz", 0.95) if "inventada" in frase else ("entailment", 0.93)
        )
        srv = _FakeServicoStreaming(
            "O trabalho noturno tem acréscimo de 20% [Fonte 1]. Afirmação inventada sem base [Fonte 1]."
        )
        responder_pergunta(
            "t-streaming",
            "u1",
            "Qual o adicional noturno?",
            None,
            redis=redis,
            gravar=lambda tid, ev: gravados.append((tid, ev)),
            servico=srv,
            verificador=verif,
        )
        eventos = [json.loads(payload) for _, payload in redis.mensagens]
        frases = [e for e in eventos if e["tipo"] == "frase"]
        self.assertEqual(len(frases), 1)
        self.assertIn("20%", frases[0]["texto"])
        self.assertFalse(any("descartado" in e.get("texto", "") for e in eventos))
        self.assertEqual(eventos[-1]["tipo"], "concluido")

        # Sem opt-in, arquivo temporário é removido após processar_documento
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp:
            tmp.write(b"conteudo")
            caminho = tmp.name
        redis2 = _FakeRedis()
        processar_documento("t-doc", "u1", caminho, guardar=False, redis=redis2, gravar=lambda *_: None)
        self.assertFalse(Path(caminho).exists())

    def test_fontes_detalhadas_paragrafo_e_trechos_usuario(self):
        self.assertEqual(extrair_citacoes_fonte("Veja [Fontes 1 e 2] e [Fonte 3]."), [1, 2, 3])

        class _FakeServicoRealFormato:
            versao = "v3.6"
            principal = type("P", (), {"modelo": "qwen3:8b-q8_0"})()

            def responder(self, _pergunta: str):
                yield {"tipo": "etapa", "etapa": "redacao", "mensagem": "Redigindo..."}
                texto = (
                    "O adicional noturno é de 20% [Fonte 1]. "
                    "Esse percentual incide sobre a hora diurna.\n\n"
                    "O documento enviado informa afastamento médico por 15 dias."
                )
                yield {"tipo": "texto", "delta": texto}
                yield {
                    "tipo": "final",
                    "texto": texto,
                    "status": "aprovada",
                    "fontes": [{"numero": 1, "tipo": "legislacao", "rotulo": "Art. 73 da CLT"}],
                    "fontes_detalhadas": [
                        {
                            "fonte": "legislacao",
                            "unidade": "clt-73",
                            "artigo_ref": "Art. 73",
                            "caminho_relativo": "codigos/clt.md",
                            "conteudo": "Art. 73. O trabalho noturno terá acréscimo de 20% sobre a hora diurna.",
                        },
                        {
                            "fonte": "precedentes",
                            "unidade": "sumula-60",
                            "nome_citacao": "Súmula 60 do TST",
                            "conteudo": "Súmula 60. O adicional noturno integra o salário.",
                        },
                    ],
                    "versao": "v3.6",
                    "segundos": 0.5,
                }

        def _fake_nli(frase: str, trecho: str):
            if "20%" in frase and "20%" in trecho:
                return ("entailment", 0.96)
            if "hora diurna" in frase and "hora diurna" in trecho:
                return ("entailment", 0.91)
            if "15 dias" in frase and "15 dias" in trecho:
                return ("entailment", 0.94)
            return ("neutral", 0.80)

        verif = VerificadorNLI(pipeline_nli=_fake_nli)
        trecho_doc = TrechoEvidencia(
            id="doc:p1b0",
            indice="trechos_usuario",
            tipo_fonte="documento_usuario",
            texto="Atestado médico: afastamento de 15 dias por motivo de saúde.",
            fonte="Documento enviado",
            versao="atual",
            nota_reranker=1.0,
        )
        eventos = []
        executar_pergunta_streaming(
            "t-det",
            "Explique o documento",
            servico=_FakeServicoRealFormato(),
            verificador=verif,
            publicar_evento=eventos.append,
            trechos_extras=[trecho_doc],
        )
        frases = [e for e in eventos if e.tipo == "frase"]
        avisos = [e for e in eventos if e.tipo == "aviso"]
        self.assertEqual(len(frases), 3)
        self.assertEqual(avisos, [])
        self.assertEqual(frases[2].trecho_id, "doc:p1b0")

    def test_rotulo_completo_clt_e_substituicao_marcadores(self):
        class _FakeServicoCLT:
            versao = "v3.6"
            principal = type("P", (), {"modelo": "qwen3:8b-q8_0"})()

            def responder(self, _pergunta: str):
                yield {"tipo": "etapa", "etapa": "redacao", "mensagem": "Redigindo..."}
                texto = "O adicional noturno mínimo é de 20% [Fonte 1]."
                yield {"tipo": "texto", "delta": texto}
                yield {
                    "tipo": "final",
                    "texto": texto,
                    "status": "aprovada",
                    "fontes": [{"numero": 1, "tipo": "legislacao", "rotulo": "Art. 73 da CLT"}],
                    "fontes_detalhadas": [
                        {
                            "fonte": "legislacao",
                            "unidade": "clt-73",
                            "artigo_ref": "Art. 73",
                            "caminho_relativo": "codigos/consolidacao-das-leis-do-trabalho.md",
                            "conteudo": "Art. 73. O trabalho noturno terá acréscimo de 20% sobre a hora diurna.",
                        }
                    ],
                    "versao": "v3.6",
                    "segundos": 0.3,
                }

        verif = VerificadorNLI(pipeline_nli=lambda _frase, _trecho: ("entailment", 0.95))
        eventos = []
        executar_pergunta_streaming(
            "t-rotulo",
            "Qual o adicional noturno?",
            servico=_FakeServicoCLT(),
            verificador=verif,
            publicar_evento=eventos.append,
        )
        frases = [e for e in eventos if e.tipo == "frase"]
        self.assertEqual(len(frases), 1)
        self.assertEqual(frases[0].fonte, "Art. 73 da CLT")
        self.assertIn("(Art. 73 da CLT)", frases[0].texto)
        self.assertNotIn("[Fonte", frases[0].texto)


if __name__ == "__main__":
    unittest.main()
