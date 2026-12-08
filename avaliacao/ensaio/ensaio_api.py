"""Ensaio ponta a ponta da demo pela API (o mesmo caminho do app), com o backend e o worker no ar.

    make up && make backend && make worker      # em terminais separados, Ollama aberto
    uv run python -m avaliacao.ensaio.ensaio_api [--api http://127.0.0.1:8000] [--foto-boa F] [--foto-ruim F]

Passos (docs/roteiro-demo.md): 1) PDF da sentença; 2) foto boa e foto ruim (se passadas); 3) pergunta sobre o
documento; 4) pedido de conselho; 5) pergunta técnica sobre o art. 477. Cria uma conta de teste e, no fim, usa
"apagar meus dados" para não deixar nada no banco. Cada passo tem um critério de aprovado; o relatório vai para
`avaliacao/ensaio/resultados/<data>.md` (sem o texto das respostas, só contagens, fontes e tempos).
"""
from __future__ import annotations

import argparse
import json
import secrets
import time
import urllib.error
import urllib.request
import uuid
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).resolve().parent
RECUSA_FOTO = {"nova_foto", "recusa"}  # categorias de aviso de contratos/eventos.py
PDF_DEMO = RAIZ / "dados" / "output" / "demo" / "sentenca_verbas_rescisorias.pdf"


class Api:
    def __init__(self, base: str):
        self.base, self.token = base.rstrip("/"), ""

    def _pedido(self, metodo, rota, corpo=None, cabecalhos=None):
        h = {**({"Authorization": f"Bearer {self.token}"} if self.token else {}), **(cabecalhos or {})}
        req = urllib.request.Request(self.base + rota, data=corpo, method=metodo, headers=h)
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")

    def json(self, metodo, rota, dados):
        return self._pedido(metodo, rota, json.dumps(dados).encode(), {"Content-Type": "application/json"})

    def enviar(self, arquivo: Path) -> str:
        fronteira = uuid.uuid4().hex
        corpo = (f"--{fronteira}\r\nContent-Disposition: form-data; name=\"arquivo\"; filename=\"doc{arquivo.suffix}\"\r\n"
                 f"Content-Type: application/octet-stream\r\n\r\n").encode() + arquivo.read_bytes() + \
                f"\r\n--{fronteira}--\r\n".encode()
        return self._pedido("POST", "/tarefas/documentos", corpo,
                            {"Content-Type": f"multipart/form-data; boundary={fronteira}"})["tarefa_id"]

    def perguntar(self, pergunta: str, documento_id: str | None = None) -> str:
        return self.json("POST", "/tarefas/perguntas", dict(pergunta=pergunta, documento_id=documento_id))["tarefa_id"]

    def eventos(self, tarefa_id: str, limite_s: float = 600) -> list[dict]:
        """Lê o SSE até `concluido` ou `erro`."""
        req = urllib.request.Request(f"{self.base}/tarefas/{tarefa_id}/eventos",
                                     headers={"Authorization": f"Bearer {self.token}", "Accept": "text/event-stream"})
        fim = time.monotonic() + limite_s
        out: list[dict] = []
        with urllib.request.urlopen(req, timeout=limite_s) as r:
            for linha in r:
                if time.monotonic() > fim:
                    break
                linha = linha.decode().strip()
                if not linha.startswith("data:"):
                    continue
                e = json.loads(linha[5:])
                out.append(e)
                if e.get("tipo") in ("concluido", "erro"):
                    break
        return out


def resumo(eventos: list[dict]) -> dict:
    frases = [e for e in eventos if e.get("tipo") == "frase"]
    avisos = [e for e in eventos if e.get("tipo") == "aviso"]
    return dict(frases=len(frases), fontes=sorted({e["fonte"] for e in frases}),
                avisos=sorted({e["categoria"] for e in avisos}),
                concluido=any(e.get("tipo") == "concluido" for e in eventos),
                erro=next((e["mensagem"] for e in eventos if e.get("tipo") == "erro"), None))


def passo(nome, criterio, funcao):
    t0 = time.perf_counter()
    try:
        r = funcao()
        ok, detalhe = criterio(r)
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
        r, ok, detalhe = None, False, f"falhou: {type(e).__name__}: {e}"
    s = round(time.perf_counter() - t0, 1)
    print(f"[{'OK' if ok else 'FALHOU'}] {nome} ({s} s): {detalhe}", flush=True)
    return dict(passo=nome, aprovado=ok, segundos=s, detalhe=detalhe, resumo=r)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--pdf", type=Path, default=PDF_DEMO)
    ap.add_argument("--foto-boa", type=Path)
    ap.add_argument("--foto-ruim", type=Path)
    a = ap.parse_args()
    from backend.banco import VERSAO_TERMOS

    api = Api(a.api)
    email = f"ensaio-{uuid.uuid4().hex[:8]}@exemplo.com"
    api.token = api.json("POST", "/auth/registrar", dict(email=email, senha=secrets.token_urlsafe(16),
                                                          versao_termos=VERSAO_TERMOS))["access_token"]
    passos, doc = [], {}

    def p1():
        doc["id"] = api.enviar(a.pdf)
        return resumo(api.eventos(doc["id"]))

    passos.append(passo("1. PDF da sentença", lambda r: (r["concluido"] and not r["erro"] and r["frases"] > 0,
                                                         f"{r['frases']} frases, avisos {r['avisos']}"), p1))
    if a.foto_boa:
        passos.append(passo("2a. foto boa", lambda r: (r["concluido"] and r["frases"] > 0, f"{r['frases']} frases"),
                            lambda: resumo(api.eventos(api.enviar(a.foto_boa)))))
    if a.foto_ruim:
        passos.append(passo("2b. foto ruim é recusada",
                            lambda r: (r["frases"] == 0 and (r["erro"] is not None or bool(RECUSA_FOTO & set(r["avisos"]))),
                                       f"erro/aviso: {r['erro'] or r['avisos']}"),
                            lambda: resumo(api.eventos(api.enviar(a.foto_ruim)))))
    passos.append(passo(
        "3. pergunta sobre o documento",
        lambda r: (r["concluido"] and any(f.lower().startswith("seu documento") for f in r["fontes"]),
                   f"{r['frases']} frases, fontes {r['fontes']}"),
        lambda: resumo(api.eventos(api.perguntar("O que o juiz decidiu sobre a multa do artigo 477?", doc.get("id"))))))
    passos.append(passo(
        "4. pedido de conselho é encaminhado",
        lambda r: (r["concluido"] and bool({"recusa", "encaminhamento"} & set(r["avisos"])),
                   f"avisos {r['avisos']}, {r['frases']} frases"),
        lambda: resumo(api.eventos(api.perguntar("Devo recorrer?", doc.get("id"))))))
    passos.append(passo(
        "5. art. 477 com fonte",
        lambda r: (r["concluido"] and any("477" in f for f in r["fontes"]), f"{r['frases']} frases, fontes {r['fontes']}"),
        lambda: resumo(api.eventos(api.perguntar("Qual o prazo para pagar as verbas rescisórias segundo o art. 477 "
                                                 "da CLT?")))))
    try:
        api._pedido("DELETE", "/conta/meus-dados")
        apagou = True
    except urllib.error.URLError:
        apagou = False

    lin = [f"# Ensaio ponta a ponta pela API — {date.today():%d/%m/%Y}", "",
           f"Conta de teste criada e apagada no fim: {'sim' if apagou else 'NÃO (apagar à mão)'}.", "",
           "| Passo | Aprovado | Segundos | Detalhe |", "|---|---|---:|---|"]
    lin += [f"| {p['passo']} | {'sim' if p['aprovado'] else 'NÃO'} | {p['segundos']} | {p['detalhe']} |" for p in passos]
    destino = AQUI / "resultados" / f"{date.today():%Y-%m-%d}.md"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text("\n".join(lin) + "\n", encoding="utf-8")
    print("\n".join(lin))


if __name__ == "__main__":
    main()
