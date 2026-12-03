"""Testes unitários do Bloco 1: índice único `corpus_juridico`, `tsv` nativo, vigência e `trechos_usuario`."""
from __future__ import annotations

import unittest

import numpy as np

from contratos import Segmentos, Trecho
from contratos.base import Posicao
from worker.evidencia.corpus_unico import (
    RecuperadorCorpusUnico,
    buscar_trechos_usuario,
    indexar_trechos_usuario,
    para_contrato_evidencias,
)
from worker.evidencia.recuperador import Configuracao


class _FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None


class _FakeConn:
    def __init__(self):
        self.queries: list[tuple[str, tuple]] = []

    def execute(self, sql: str, params: tuple = ()):
        self.queries.append((sql, params))
        if "SELECT id FROM corpus_juridico, websearch_to_tsquery" in sql:
            return _FakeResult([("lei:1",)])
        if "SELECT id FROM corpus_juridico" in sql:
            return _FakeResult([("lei:1",)])
        if "SELECT id, unidade_id, tipo_fonte" in sql:
            return _FakeResult(
                [
                    (
                        "lei:1",
                        "art-73",
                        "lei",
                        "codigos/clt.md",
                        "Art. 73 da CLT",
                        "ec141_2026_notas_divisor",
                        None,
                        None,
                        "Art. 73. Adicional noturno de 20%.",
                        "Art. 73. Adicional noturno de 20% sobre a hora diurna.",
                        {"artigo_ref": "Art. 73"},
                    )
                ]
            )
        if "SELECT id FROM trechos_usuario" in sql:
            return _FakeResult([("t1:b1",)])
        if "SELECT id, tarefa_id, parte, texto, posicao FROM trechos_usuario" in sql:
            return _FakeResult([("t1:b1", "t1", "dispositivo", "Julgo procedente.", {"pagina": 1})])
        return _FakeResult([])


class _FakeEncoder:
    def encode(self, textos, **_kwargs):
        return np.array([[1.0, 0.0, 0.0] for _ in textos], dtype=np.float32)


class TestCorpusUnico(unittest.TestCase):
    def test_busca_hibrida_corpus_unico_usa_tsv_e_vigencia(self):
        conn = _FakeConn()
        rec = RecuperadorCorpusUnico(conn, encoder=_FakeEncoder(), reranker=None)
        cfg = Configuracao(fontes=("legislacao",), entrega_por_fonte={"legislacao": 1}, expandir_sinonimos=False)
        entregues, diag = rec.buscar("adicional noturno", cfg)

        self.assertEqual(len(entregues), 1)
        self.assertEqual(entregues[0]["unidade"], "art-73")
        self.assertIn("20% sobre a hora diurna", entregues[0]["texto"])
        self.assertEqual(diag["indice"], "corpus_juridico")

        sqls = "\n".join(q[0] for q in conn.queries)
        self.assertIn("estado = 'em_uso'", sqls)
        self.assertIn("vigencia_fim IS NULL OR vigencia_fim >= CURRENT_DATE", sqls)
        self.assertIn("websearch_to_tsquery('portuguese'", sqls)

        ev = para_contrato_evidencias("tarefa-1", "adicional noturno", entregues)
        self.assertEqual(ev.trechos[0].indice, "corpus_juridico")
        self.assertEqual(ev.trechos[0].fonte, "Art. 73 da CLT")

    def test_trechos_usuario_exige_conta_id_isolamento(self):
        conn = _FakeConn()
        with self.assertRaises(ValueError):
            buscar_trechos_usuario(conn, "", "adicional", np.array([1.0, 0.0, 0.0], dtype=np.float32))

        segs = Segmentos(
            tarefa_id="t1",
            metodo="regras",
            trechos=[
                Trecho(
                    id="b1",
                    parte="dispositivo",
                    texto="Julgo procedente.",
                    posicoes=[Posicao(pagina=1, x0=0, y0=0, x1=1, y1=1)],
                )
            ],
        )
        inseridos = indexar_trechos_usuario(conn, "conta-123", "t1", segs, _FakeEncoder())
        self.assertEqual(inseridos, 1)

        achados = buscar_trechos_usuario(conn, "conta-123", "procedente", np.array([1.0, 0.0, 0.0], dtype=np.float32))
        self.assertEqual(len(achados), 1)
        self.assertEqual(achados[0]["id"], "t1:b1")


if __name__ == "__main__":
    unittest.main()
