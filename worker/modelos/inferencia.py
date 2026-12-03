"""Inferência dos modelos supervisionados e extração de campos com abstenção calibrada (RNF04)."""
from __future__ import annotations

from typing import Any

from contratos import Classificacao, Segmentos
from treino.extrator_campos_basico import extrair_campos, extrair_resultados_pedidos

_PALAVRAS_TIPO = {
    "sentenca": ("sentença", "ante o exposto", "julgo procedente", "julgo improcedente"),
    "acordao": ("acórdão", "acordam os desembargadores", "recurso ordinário"),
    "despacho": ("despacho", "intime-se", "cite-se"),
    "ata_audiencia": ("ata de audiência", "termo de audiência", "conciliação"),
    "peticao_inicial": ("petição inicial", "dos fatos", "dos pedidos", "requer a procedência"),
}

_MAPA_FASE = {
    "peticao_inicial": "peticao_inicial",
    "ata_audiencia": "audiencia",
    "sentenca": "sentenca",
    "acordao": "recurso",
    "despacho": "instrucao",
}


def classificar_documento(
    segmentos: Segmentos,
    *,
    modelo_tipo_fase: Any = None,
    limiar_abstencao: float = 0.6,
) -> Classificacao:
    """Classifica tipo/fase e extrai campos/pedidos; abaixo do limiar ativa `abstencao=True`."""
    texto_completo = "\n".join(t.texto for t in segmentos.trechos)
    tipo: str | None = None
    conf_tipo = 0.0
    fase: str | None = None
    conf_fase = 0.0

    if modelo_tipo_fase is not None and hasattr(modelo_tipo_fase, "predict_proba"):
        probs = modelo_tipo_fase.predict_proba([texto_completo])[0]
        classes = list(modelo_tipo_fase.classes_)
        idx = int(probs.argmax())
        conf_tipo = float(probs[idx])
        rotulo = str(classes[idx])
        if ":" in rotulo:
            tipo, fase = rotulo.split(":", 1)
        else:
            tipo = rotulo
            fase = _MAPA_FASE.get(tipo, "instrucao")
        conf_fase = conf_tipo
    else:
        low = texto_completo.lower()
        melhor_tipo, melhor_hits = None, 0
        for t_nome, pistas in _PALAVRAS_TIPO.items():
            hits = sum(1 for p in pistas if p in low)
            if hits > melhor_hits:
                melhor_tipo, melhor_hits = t_nome, hits
        if melhor_tipo and melhor_hits > 0:
            tipo = melhor_tipo
            conf_tipo = min(0.9, 0.45 + 0.15 * melhor_hits)
            fase = _MAPA_FASE.get(tipo, "instrucao")
            conf_fase = max(0.5, conf_tipo - 0.05)

    abstencao = conf_tipo < limiar_abstencao or conf_fase < limiar_abstencao
    if abstencao:
        tipo = tipo if conf_tipo >= limiar_abstencao else None
        fase = fase if conf_fase >= limiar_abstencao else None

    return Classificacao(
        tarefa_id=segmentos.tarefa_id,
        tipo_documento=tipo,
        confianca_tipo=conf_tipo,
        fase=fase,
        confianca_fase=conf_fase,
        campos=extrair_campos(segmentos),
        pedidos=extrair_resultados_pedidos(segmentos),
        abstencao=abstencao,
    )
