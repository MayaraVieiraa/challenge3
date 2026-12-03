"""Testes unitários do Bloco 3: anonimização, divisão sem vazamento, Kappa, NLI seed, baseline e MLflow."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from avaliacao.benchmark_verificador import avaliar_pares_nli
from avaliacao.monitoramento_deriva import gerar_relatorio_deriva
from contratos import Segmentos, Trecho
from contratos.base import Posicao
from treino.baseline_tfidf import treinar_baseline
from treino.extrator_campos import extrair_campos, extrair_resultados_pedidos
from worker.evidencia.verificador import VerificadorNLI
from worker.ingestao.scripts.exportar_label_studio import calcular_kappa_cohen, gerar_tarefas_label_studio
from worker.leitura.anonimizador import anonimizar_texto, dividir_por_processo
from worker.modelos.inferencia import classificar_documento
from worker.modelos.registro import carregar_em_uso, versoes_carregadas

ROOT = Path(__file__).resolve().parents[2]


class TestMLDadosSemana1A3(unittest.TestCase):
    def test_anonimizador_e_divisao_por_processo(self):
        texto = "RECLAMANTE: João da Silva, CPF 123.456.789-00, e-mail joao@teste.com, OAB/DF 12345."
        limpo, contagens = anonimizar_texto(texto)
        self.assertNotIn("123.456.789-00", limpo)
        self.assertNotIn("João da Silva", limpo)
        self.assertNotIn("joao@teste.com", limpo)
        self.assertEqual(contagens["cpf"], 1)
        self.assertEqual(contagens["pessoa"], 1)

        regs = [{"id": f"d{i}", "processo_id": f"proc-{i // 2}", "texto": "x"} for i in range(12)]
        divs = dividir_por_processo(regs)
        pids = {nome: {r["processo_id"] for r in itens} for nome, itens in divs.items()}
        self.assertFalse(pids["treino"] & pids["validacao"])
        self.assertFalse(pids["treino"] & pids["teste"])
        self.assertFalse(pids["validacao"] & pids["teste"])

    def test_kappa_e_tarefas_label_studio(self):
        kappa = calcular_kappa_cohen(["a", "b", "a", "c"], ["a", "b", "a", "c"])
        self.assertAlmostEqual(kappa, 1.0)
        tarefas = gerar_tarefas_label_studio([{"id": str(i), "texto": "t"} for i in range(10)], fracao_dupla=0.25)
        self.assertGreaterEqual(sum(1 for t in tarefas if t["data"]["dupla_anotacao"]), 2)

    def test_benchmark_nli_sobre_seed_curadoria(self):
        pares = [
            json.loads(linha)
            for linha in (ROOT / "avaliacao/pares_ouro/nli_seed_curadoria.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if linha.strip()
        ]
        self.assertEqual(len(pares), 18)
        verif = VerificadorNLI(pipeline_nli=lambda frase, trecho: ("entailment", 0.9))
        res = avaliar_pares_nli(pares, verif)
        # Regras determinísticas devem barrar as inversões procedente/improcedente e deferido/indeferido
        self.assertGreaterEqual(res["erros_graves_bloqueados"], 3)

    def test_baseline_tfidf_extrator_registro_e_deriva(self):
        treino = [
            {
                "id": "1",
                "processo_id": "p1",
                "texto": "ANTE O EXPOSTO julgo procedente horas extras",
                "rotulo": "sentenca",
            },
            {"id": "2", "processo_id": "p2", "texto": "julgo improcedente o pedido", "rotulo": "sentenca"},
            {
                "id": "3",
                "processo_id": "p3",
                "texto": "ata de audiência de conciliação designada",
                "rotulo": "ata_audiencia",
            },
            {
                "id": "4",
                "processo_id": "p4",
                "texto": "termo de audiência inicial das partes",
                "rotulo": "ata_audiencia",
            },
        ]
        val = [
            {"id": "5", "processo_id": "p5", "texto": "julgo procedente o pedido de férias", "rotulo": "sentenca"},
            {"id": "6", "processo_id": "p6", "texto": "ata de audiência una", "rotulo": "ata_audiencia"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            rel = treinar_baseline(treino, val, tarefa="classificador_tipo_fase", saida_dir=Path(tmp))
            self.assertEqual(rel["modelo"], "baseline_tfidf_logreg")
            self.assertTrue((Path(tmp) / "classificador_tipo_fase_baseline.pkl").is_file())

        segs = Segmentos(
            tarefa_id="t1",
            metodo="regras",
            trechos=[
                Trecho(
                    id="b1",
                    parte="dispositivo",
                    texto=(
                        "Processo 0001234-56.2026.5.10.0001. ANTE O EXPOSTO, julgo PROCEDENTE "
                        "o pedido de horas extras. Condeno em R$ 15.000,00."
                    ),
                    posicoes=[Posicao(pagina=1, x0=0, y0=0, x1=10, y1=10)],
                )
            ],
        )
        campos = {c.nome: c.valor for c in extrair_campos(segs)}
        self.assertEqual(campos["numero_processo"], "0001234-56.2026.5.10.0001")
        pedidos = extrair_resultados_pedidos(segs)
        self.assertEqual(pedidos[0].resultado, "procedente")
        cls = classificar_documento(segs)
        self.assertEqual(cls.tipo_documento, "sentenca")

        class _FakeClient:
            def get_model_version_by_alias(self, nome, alias):
                if nome == "reranker":
                    return type("MV", (), {"version": "3"})()
                raise KeyError(nome)

        carregados = carregar_em_uso(
            tracking_uri="http://mlflow:5000", cliente_mlflow=_FakeClient(), carregar_pyfunc=lambda uri: uri
        )
        self.assertEqual(versoes_carregadas(carregados), {"reranker": "3"})

        deriva = gerar_relatorio_deriva(
            [{"tarefa_id": "1", "confianca": 0.9, "tipo_documento": "sentenca"}],
            [{"tarefa_id": "2", "confianca": 0.4, "tipo_documento": "sentenca"}],
        )
        self.assertEqual(len(deriva["fila_aprendizado_ativo"]), 1)


if __name__ == "__main__":
    unittest.main()
