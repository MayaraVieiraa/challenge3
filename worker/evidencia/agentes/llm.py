"""Cliente mínimo do Ollama com saída estruturada (JSON Schema) e uma nova tentativa fora do contrato."""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

M = TypeVar("M", bound=BaseModel)


class LLM(Protocol):
    modelo: str

    def gerar(self, sistema: str, usuario: str, formato: type[M]) -> M: ...


class SaidaForaDoContrato(RuntimeError):
    pass


# Limite de tokens gerados por tipo de resposta (nome do esquema). Sem entrada aqui vale o num_predict geral (1500).
# Medição de 08/12: máximo de 580 tokens na Análise e 507 na Comunicação; o limite corta só a repetição sem fim.
LIMITES_SAIDA: dict[str, int] = {"ExplicacaoLLM": 900, "ComunicacaoLLM": 900, "ConsultaReformulada": 150}


class ClienteOllama:
    def __init__(self, modelo: str | None = None, host: str | None = None, timeout: float = 300):
        self.modelo = modelo or os.getenv("LLM_MODELO", "qwen3:8b")
        self.host = (host or os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")).rstrip("/")
        self.timeout = timeout
        # Mesmas opções da geração herdada (worker/evidencia/explicador.py), para comparabilidade.
        self.opcoes = dict(temperature=0, seed=42, num_ctx=16384, num_predict=1500)
        # Por quanto tempo o Ollama mantém o modelo na memória depois de cada chamada. O padrão dele (5 min) faz a
        # primeira pergunta depois de uma pausa recarregar o modelo (~12 s no M4, medição de 08/12).
        self.keep_alive = os.getenv("LLM_KEEP_ALIVE", "1h")

    def _opcoes(self, formato: type[BaseModel] | None) -> dict:
        limite = LIMITES_SAIDA.get(formato.__name__) if formato is not None else None
        return {**self.opcoes, "num_predict": limite} if limite else self.opcoes

    def _chamar(self, sistema: str, usuario: str, schema: dict, formato: type[BaseModel] | None = None) -> str:
        corpo = dict(model=self.modelo, stream=False, think=False, format=schema, options=self._opcoes(formato),
                     keep_alive=self.keep_alive,
                     messages=[dict(role="system", content=sistema), dict(role="user", content=usuario)])
        return self._chamar_bruto(corpo)["message"]["content"]

    def aquecer(self) -> None:
        """Carrega o modelo no Ollama sem gerar nada (mensagens vazias), para a 1ª pergunta não pagar a carga."""
        self._chamar_bruto(dict(model=self.modelo, messages=[], stream=False, keep_alive=self.keep_alive,
                                options=dict(num_ctx=self.opcoes["num_ctx"])))

    def _chamar_bruto(self, corpo: dict) -> dict:
        """Resposta inteira do Ollama (inclui os tempos de carga, leitura do prompt e geração)."""
        req = urllib.request.Request(f"{self.host}/api/chat", data=json.dumps(corpo).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read())

    def gerar(self, sistema: str, usuario: str, formato: type[M]) -> M:
        schema = formato.model_json_schema()
        erro = None
        for _ in range(2):  # manual: "LLM devolve saída fora do contrato → refaz uma vez"
            texto = self._chamar(sistema, usuario, schema, formato)
            try:
                return formato.model_validate_json(texto)
            except ValidationError as e:
                erro = e
        raise SaidaForaDoContrato(str(erro))
