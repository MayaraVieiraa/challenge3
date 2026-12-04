from worker.armazenamento import arquivo_local


def test_arquivo_local_sem_opt_in_e_apagado(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF")
    with arquivo_local(str(f), guardar=False) as c:
        assert c == str(f)
    assert not f.exists()


def test_arquivo_local_com_opt_in_fica(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF")
    with arquivo_local(str(f), guardar=True):
        pass
    assert f.exists()


def test_falha_com_nova_tentativa_mantem_a_entrada(tmp_path):
    f = tmp_path / "doc.pdf"
    f.write_bytes(b"%PDF")
    try:
        with arquivo_local(str(f), guardar=False, ultima_tentativa=False):
            raise RuntimeError("LLM fora")
    except RuntimeError:
        pass
    assert f.exists()  # o RQ vai tentar de novo com o mesmo arquivo
    try:
        with arquivo_local(str(f), guardar=False, ultima_tentativa=True):
            raise RuntimeError("LLM fora")
    except RuntimeError:
        pass
    assert not f.exists()  # última falha: sem opt-in, some (RNF01)


def test_sucesso_apaga_mesmo_antes_da_ultima_tentativa(tmp_path):
    f = tmp_path / "doc.pdf"
    f.write_bytes(b"%PDF")
    with arquivo_local(str(f), guardar=False, ultima_tentativa=False):
        pass
    assert not f.exists()
