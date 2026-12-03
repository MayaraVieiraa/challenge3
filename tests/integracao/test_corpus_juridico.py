"""Ciclo do índice único com Postgres real: candidata → promoção → em uso → histórico. Roda com `make up` (ou no
workflow integracao.yml); usa versões de teste e apaga o que criou."""
import os

import pytest

pytestmark = pytest.mark.integracao
np = pytest.importorskip("numpy")
pytest.importorskip("pgvector")


@pytest.fixture
def conexao():
    if not os.getenv("DATABASE_URL"):
        pytest.skip("DATABASE_URL não definido")
    from worker.ingestao.corpus_juridico import conectar

    try:
        c = conectar()
    except Exception:  # noqa: BLE001
        pytest.skip("Postgres fora do ar")
    if c.execute("SELECT to_regclass('corpus_juridico')").fetchone()[0] is None:
        pytest.skip("tabela corpus_juridico não existe: rode `make migrar`")
    antes = c.execute("SELECT versao FROM corpus_juridico WHERE estado = 'em_uso' LIMIT 1").fetchone()
    yield c
    c.execute("DELETE FROM corpus_juridico WHERE versao LIKE 'teste-%'")
    if antes:  # devolve a versão que estava em uso
        c.execute("UPDATE corpus_juridico SET estado = 'em_uso' WHERE versao = %s", (antes[0],))
    c.close()


def _lote(versao):
    from worker.ingestao.corpus_juridico import Lote

    docs = [dict(id="lei:t1", tipo_fonte="lei", fonte="CLT, Art. 477", texto="Prazo de dez dias.", origem="planalto"),
            dict(id="jur:t2", tipo_fonte="sumula", fonte="Súmula 425 do TST", texto="Jus postulandi.",
                 versao="recorte")]
    v = np.random.default_rng(0).normal(size=(2, 1024)).astype("float32")
    return Lote(versao=versao, docs=docs, vetores=v / np.linalg.norm(v, axis=1, keepdims=True))


def test_candidata_promovida_vira_em_uso_e_a_anterior_vira_historico(conexao):
    from worker.ingestao.corpus_juridico import gravar_candidata, ler_versao, promover

    a, b = _lote("teste-a"), _lote("teste-b")
    assert gravar_candidata(conexao, a) == 2
    gravar_candidata(conexao, a)  # reexecutar não duplica
    assert conexao.execute("SELECT count(*) FROM corpus_juridico WHERE versao = 'teste-a'").fetchone()[0] == 2

    promover(conexao, "teste-a", aprovado_por="teste")
    versao, docs, vetores = ler_versao(conexao)
    por_id = {d["id"]: (d, v) for d, v in zip(docs, vetores, strict=True)}  # a leitura ordena por id
    assert versao == "teste-a" and por_id["lei:t1"][0]["fonte"] == "CLT, Art. 477"
    assert por_id["jur:t2"][0]["tipo_fonte"] == "sumula"
    assert np.allclose(por_id["lei:t1"][1], a.vetores[0], atol=1e-6)

    gravar_candidata(conexao, b)
    promover(conexao, "teste-b", aprovado_por="teste")
    estados = dict(conexao.execute("SELECT versao, min(estado) FROM corpus_juridico WHERE versao LIKE 'teste-%' "
                                   "GROUP BY 1").fetchall())
    assert estados == {"teste-a": "historico", "teste-b": "em_uso"}


def test_promover_versao_inexistente_nao_mexe_na_em_uso(conexao):
    from worker.ingestao.corpus_juridico import gravar_candidata, promover

    gravar_candidata(conexao, _lote("teste-c"))
    promover(conexao, "teste-c", aprovado_por="teste")
    with pytest.raises(ValueError):
        promover(conexao, "teste-nao-existe", aprovado_por="teste")
    assert conexao.execute("SELECT count(*) FROM corpus_juridico WHERE versao = 'teste-c' AND estado = 'em_uso'"
                           ).fetchone()[0] == 2
