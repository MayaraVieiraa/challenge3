"""O catálogo de prompts (prompts/README.md) precisa registrar o sha256 atual de cada prompt versionado."""
import importlib.util
import re
from pathlib import Path

PASTA = Path(__file__).resolve().parents[2] / "prompts"
# Linha da tabela de hashes: | `analise/v2` | ... | `<64 dígitos hexadecimais>` |
LINHA = re.compile(r"^\| `([\w-]+/v[\w.]+)` \|.*\| `([0-9a-f]{64})` \|$", re.MULTILINE)


def _hashes_atuais() -> dict[str, str]:
    spec = importlib.util.spec_from_file_location("hashes_de_prompts", PASTA / "hashes.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.hashes()


def _catalogo() -> list[tuple[str, str]]:
    return LINHA.findall((PASTA / "README.md").read_text(encoding="utf-8"))


def test_todo_prompt_esta_no_catalogo_uma_vez():
    ids = [prompt_id for prompt_id, _ in _catalogo()]
    assert sorted(ids) == sorted(_hashes_atuais()), "prompts/README.md e prompts/*/*.md listam prompts diferentes"


def test_hash_do_catalogo_confere_com_o_arquivo():
    atuais = _hashes_atuais()
    diferentes = [f"{prompt_id}: catálogo {valor[:12]}…, arquivo {atuais.get(prompt_id, 'ausente')[:12]}…"
                  for prompt_id, valor in _catalogo() if atuais.get(prompt_id) != valor]
    assert not diferentes, (
        "Prompt mudou sem atualizar o catálogo. Prefira criar uma versão nova (vN+1); "
        "rode `python prompts/hashes.py` e atualize prompts/README.md.\n" + "\n".join(diferentes))
