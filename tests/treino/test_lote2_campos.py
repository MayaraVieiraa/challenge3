"""Lote 2 do extrator: o trecho de conferência não leva nome de parte, advogado nem OAB; o pontuador só conta linhas
revisadas."""
import csv

from treino.lote2_campos import COLUNAS, _onde, _so_papeis, pontuar

CABECALHO = """PODER JUDICIÁRIO
PROCESSO n.º 0000123-45.2024.5.10.0001 - RECURSO ORDINÁRIO TRABALHISTA (1009)
RELATOR: DESEMBARGADOR FULANO DE TAL
RECORRENTE: MARIA DA SILVA SOUZA
ADVOGADO: JOSE PEREIRA - OAB: DF0012345
RECORRIDO: EMPRESA EXEMPLO LTDA
ORIGEM: 1ª VARA DO TRABALHO DE BRASÍLIA (JUIZ BELTRANO)
EMENTA
HORAS EXTRAS. CARTÕES DE PONTO. Devidas.
"""


def test_linhas_de_pessoa_ficam_so_com_o_papel():
    s = _so_papeis(CABECALHO)
    assert "MARIA" not in s and "JOSE" not in s and "EMPRESA EXEMPLO" not in s and "BELTRANO" not in s
    assert "RECORRENTE: [OMITIDO]" in s and "DF0012345" not in s


def test_papeis_do_cabecalho_sao_so_rotulos():
    onde = _onde("papeis_partes", CABECALHO, "recorrente, recorrido")
    assert onde == "RECORRENTE, ADVOGADO, RECORRIDO, ORIGEM"


def test_pontuar_ignora_linha_sem_revisao(tmp_path):
    arq = tmp_path / "lote.csv"
    with arq.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS)
        w.writeheader()
        for correto in ("sim", "Não", "parcial", ""):
            w.writerow(dict(doc="d", campo="pedidos", previsto="HORAS EXTRAS", onde_conferir="", correto=correto,
                            valor_correto="", revisor="x"))
    r = pontuar(arq)["campos"]["pedidos"]
    assert r["revisados"] == 3 and r["acerto"] == round(1 / 3, 3) and r["errado"] == round(1 / 3, 3)
