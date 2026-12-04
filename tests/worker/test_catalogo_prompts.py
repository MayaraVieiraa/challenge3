"""Catálogo de prompts (#130): o hash registrado bate com o arquivo; prompt muda criando uma versão nova."""
from hashlib import sha256
from pathlib import Path

import yaml

PASTA = Path(__file__).resolve().parents[2] / "prompts"
REGISTRO = yaml.safe_load((PASTA / "catalogo.yml").read_text(encoding="utf-8"))


def test_todo_prompt_esta_no_catalogo_e_todo_registro_tem_arquivo():
    arquivos = {p.relative_to(PASTA).with_suffix("").as_posix() for p in PASTA.glob("*/*.md")}
    assert arquivos == set(REGISTRO)


def test_nenhum_prompt_mudou_sem_versao_nova():
    mudaram = [k for k, h in REGISTRO.items() if sha256((PASTA / f"{k}.md").read_bytes()).hexdigest() != h]
    assert not mudaram, f"texto alterado sem versão nova (ou sem atualizar prompts/catalogo.yml): {mudaram}"
