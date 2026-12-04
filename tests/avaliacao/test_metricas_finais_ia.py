"""O quadro de métricas finais lê os relatórios existentes e conta frase sem trecho como falta de rastreabilidade."""
import json

import avaliacao.metricas_finais_ia as m


def test_quadro_conta_frase_sem_trecho_e_aponta_a_origem(tmp_path, monkeypatch):
    configs = tmp_path / "configs"
    configs.mkdir()
    resumo = dict(n=2, recusa_correta=2, fonte_ok=1, fonte_n=1, frases=3, erros_graves=1, legibilidade=60.0,
                  segundos_media=90.0)
    casos = [dict(erros_graves=["A empresa deve pagar… → frase sem trecho de apoio"]), dict(erros_graves=[])]
    (configs / "2026-12-03_qwen3-8b.json").write_text(json.dumps(
        {m.COMPLETA: dict(resumo=resumo, casos=casos)}), encoding="utf-8")
    monkeypatch.setattr(m, "RAIZ", tmp_path)
    monkeypatch.setattr(m, "REL", tmp_path / "nao_existe")
    monkeypatch.setattr(m, "RES", tmp_path / "res")
    monkeypatch.setattr(m, "CONFIGS", configs)
    linhas = {x["metrica"]: x for x in m.coletar()["linhas"]}
    assert linhas["Frases entregues com trecho citado"]["valor"] == "2/3"
    assert linhas["Recusa correta na bateria (sistema completo)"]["origem"] == "configs/2026-12-03_qwen3-8b.json"
    assert "Versões gravadas em cada resultado" in linhas  # relatórios ausentes não quebram o quadro
