"""Imprime o sha256 de cada prompt versionado em prompts/<componente>/vN.md.

Uso: python prompts/hashes.py

O hash é calculado sobre o texto lido em UTF-8, como o worker faz (worker/evidencia/agentes/analise.py,
PROMPT_SHA256). O catálogo (prompts/README.md) registra esses valores e tests/contratos/test_prompts.py compara.
"""
from hashlib import sha256
from pathlib import Path

PASTA = Path(__file__).resolve().parent


def hashes(pasta: Path = PASTA) -> dict[str, str]:
    """{'analise/v2': sha256, ...} de todos os prompts da pasta."""
    arquivos = sorted(pasta.glob("*/*.md"))
    return {a.relative_to(pasta).with_suffix("").as_posix(): sha256(a.read_text(encoding="utf-8").encode()).hexdigest()
            for a in arquivos}


if __name__ == "__main__":
    for prompt_id, valor in hashes().items():
        print(f"{valor}  {prompt_id}")
