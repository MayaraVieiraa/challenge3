"""Testes unitários do Bloco 4 & 5: OCR, limpeza PDF, catálogos RF05/RF08, LGPD backend e quarentena v3.6."""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from avaliacao.scripts.exportar_quarentena_curadoria import coletar_quarentena, exportar_revisao_quarentena
from backend.armazenamento import ArmazenamentoOriginais, cifrar_bytes, decifrar_bytes
from backend.banco import apagar_dados_usuario, ler_trechos_usuario
from backend.logs import montar_registro
from worker.evidencia.catalogos import GLOSSARIO_TRABALHISTA, carregar_catalogo_fases, carregar_checklists_provas
from worker.leitura.leitor_v36 import corrigir_hifenizacao, remover_cabecalho_rodape
from worker.leitura.ocr_v36 import avaliar_qualidade_imagem, ler_imagem_ocr


class _FakeMinio:
    def __init__(self):
        self.objs: dict[str, bytes] = {}

    def put_object(self, _bucket, key, data, length, **_kwargs):
        self.objs[key] = data.read(length)

    def list_objects(self, _bucket, prefix="", recursive=True):
        return [type("Obj", (), {"object_name": k})() for k in sorted(self.objs) if k.startswith(prefix)]

    def remove_object(self, _bucket, key):
        self.objs.pop(key, None)


class _FakeDB:
    def __init__(self):
        self.sqls: list[tuple[str, tuple]] = []

    def execute(self, sql: str, params: tuple = ()):
        self.sqls.append((sql, params))
        return type("Res", (), {"fetchall": lambda self: [("t1:b1", "t1", "dispositivo", "Texto", {"pagina": 1})]})()


class TestProdutoLGPDOCR(unittest.TestCase):
    def test_leitor_hifenizacao_cabecalho_e_ocr(self):
        self.assertEqual(corrigir_hifenizacao("traba-\nlhador"), "trabalhador")
        paginas = [
            [("TRT-10 Pág. 1", (0, 0, 10, 1)), ("Texto A", (0, 2, 10, 5))],
            [("TRT-10 Pág. 2", (0, 0, 10, 1)), ("Texto B", (0, 2, 10, 5))],
            [("TRT-10 Pág. 3", (0, 0, 10, 1)), ("Texto C", (0, 2, 10, 5))],
        ]
        limpas = remover_cabecalho_rodape(paginas)
        self.assertTrue(all(len(p) == 1 for p in limpas))

        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "ruim.jpg"
            arq.write_bytes(b"123")
            q = avaliar_qualidade_imagem(str(arq))
            self.assertFalse(q.ok)
            doc = ler_imagem_ocr("t-ocr", str(arq))
            self.assertEqual(doc.origem, "ocr")
            self.assertEqual(doc.qualidade_leitura, 0.0)

    def test_catalogos_rf05_rf08_e_quarentena_v3_6(self):
        fases = carregar_catalogo_fases()
        checks = carregar_checklists_provas()
        self.assertTrue(any(f.get("exige_advogado") for f in fases["fases"]))
        self.assertGreaterEqual(len(checks["por_pedido"]), 4)
        self.assertIn("dispositivo", GLOSSARIO_TRABALHISTA)

        itens = coletar_quarentena()
        self.assertGreater(len(itens), 0)
        with tempfile.TemporaryDirectory() as tmp:
            csv_p, html_p, total = exportar_revisao_quarentena(Path(tmp))
            self.assertEqual(total, len(itens))
            self.assertTrue(csv_p.is_file() and html_p.is_file())

    def test_lgpd_logs_cripto_isolamento_e_apagar_dados(self):
        linha = montar_registro("doc_enviado", tarefa_id="t1", texto="SEGREDO", cpf="123.456.789-00", guardar=True)
        self.assertNotIn("SEGREDO", linha)
        self.assertNotIn("123.456.789-00", linha)
        self.assertIn("t1", linha)

        cifrado = cifrar_bytes(b"documento secreto", "chave-teste")
        self.assertNotEqual(cifrado, b"documento secreto")
        self.assertEqual(decifrar_bytes(cifrado, "chave-teste"), b"documento secreto")

        fake_minio = _FakeMinio()
        arm = ArmazenamentoOriginais(
            endpoint="minio:9000", access_key="a", secret_key="b", chave_cripto="k", cliente=fake_minio
        )
        with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
            tmp.write(b"%PDF-1.4")
            tmp.flush()
            chave = arm.guardar_original("conta-1", "t1", tmp.name)
        self.assertIn(chave, fake_minio.objs)

        db = _FakeDB()
        with self.assertRaises(ValueError):
            ler_trechos_usuario(db, "")
        with self.assertRaises(ValueError):
            ler_trechos_usuario(db, "anonimo")
        achados = ler_trechos_usuario(db, "conta-1")
        self.assertEqual(len(achados), 1)

        resumo = apagar_dados_usuario(db, "conta-1", armazenamento=arm)
        self.assertEqual(resumo["originais_removidos"], 1)
        self.assertEqual(fake_minio.objs, {})
        self.assertTrue(any("DELETE FROM contas" in sql for sql, _ in db.sqls))

    def test_ocr_imagem_nitida_macos_vision(self):
        if sys.platform != "darwin" or not shutil.which("swift"):
            self.skipTest("Fallback Apple Vision requer macOS com swift disponível.")
        from PIL import Image, ImageDraw, ImageFont

        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "atestado_teste.png"
            img = Image.new("RGB", (900, 450), color=(255, 255, 255))
            draw = ImageDraw.Draw(img)
            fonte = ImageFont.load_default(size=42)
            draw.text((40, 60), "ATESTADO MEDICO TRABALHISTA", fill=(0, 0, 0), font=fonte)
            draw.text((40, 140), "AFASTAMENTO POR 15 DIAS CLT ART 477", fill=(0, 0, 0), font=fonte)
            draw.text((40, 220), "JUSTICA DO TRABALHO BRASIL", fill=(0, 0, 0), font=fonte)
            img.save(img_path)

            doc = ler_imagem_ocr("t-vision", str(img_path))
            self.assertEqual(doc.origem, "ocr")
            self.assertGreater(doc.qualidade_leitura, 0.4, msg=doc.motivo_baixa_qualidade)
            texto_extraido = " ".join(b.texto.upper() for p in doc.paginas for b in p.blocos)
            self.assertIn("ATESTADO", texto_extraido)


if __name__ == "__main__":
    unittest.main()
