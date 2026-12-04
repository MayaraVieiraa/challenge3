"""Ajuste fino de BERTimbau com LoRA (PEFT): só é promovido como candidato se superar o baseline na validação."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from treino.comum import (  # noqa: E402
    carregar_jsonl,
    garantir_sem_vazamento,
    metricas_classificacao,
    registrar_mlflow,
)

MODELO_BASE_PADRAO = "neuralmind/bert-base-portuguese-cased"


def comparar_com_baseline(macro_f1_bertimbau: float, caminho_metricas_baseline: Path | None) -> dict[str, Any]:
    """Verifica se o BERTimbau superou o baseline na validação (regra do manual)."""
    if caminho_metricas_baseline is None or not caminho_metricas_baseline.is_file():
        return {"baseline_disponivel": False, "superou_baseline": True, "delta_macro_f1": None}
    dados = json.loads(caminho_metricas_baseline.read_text(encoding="utf-8"))
    f1_base = float(dados["metricas_validacao"]["macro_f1"])
    return {
        "baseline_disponivel": True,
        "macro_f1_baseline": f1_base,
        "superou_baseline": macro_f1_bertimbau > f1_base,
        "delta_macro_f1": macro_f1_bertimbau - f1_base,
    }


def treinar_bertimbau_lora(
    treino: list[dict[str, Any]],
    validacao: list[dict[str, Any]],
    *,
    tarefa: str,
    campo_texto: str = "texto",
    campo_rotulo: str = "rotulo",
    modelo_base: str = MODELO_BASE_PADRAO,
    saida_dir: Path = ROOT / "models/bertimbau_lora",
    metricas_baseline: Path | None = None,
    epocas: int = 3,
    batch_size: int = 8,
    lr: float = 2e-4,
) -> dict[str, Any]:
    """Executa ajuste fino LoRA sobre BERTimbau e compara contra o baseline antes de registrar candidato."""
    garantir_sem_vazamento(treino, validacao)
    import torch
    from peft import LoraConfig, TaskType, get_peft_model
    from torch.utils.data import DataLoader, Dataset
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    rotulos = sorted({str(r[campo_rotulo]) for r in treino})
    label2id = {lbl: i for i, lbl in enumerate(rotulos)}
    id2label = {i: lbl for lbl, i in label2id.items()}

    tokenizer = AutoTokenizer.from_pretrained(modelo_base)
    base_model = AutoModelForSequenceClassification.from_pretrained(
        modelo_base,
        num_labels=len(rotulos),
        id2label=id2label,
        label2id=label2id,
    )
    lora_cfg = LoraConfig(
        task_type=TaskType.SEQ_CLS,
        r=8,
        lora_alpha=16,
        lora_dropout=0.1,
        target_modules=["query", "value"],
    )
    model = get_peft_model(base_model, lora_cfg)
    device = torch.device(
        "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    )
    model.to(device)

    class _DS(Dataset):
        def __init__(self, itens: list[dict[str, Any]]) -> None:
            self.itens = itens

        def __len__(self) -> int:
            return len(self.itens)

        def __getitem__(self, idx: int) -> dict[str, Any]:
            r = self.itens[idx]
            return {"texto": str(r[campo_texto]), "label": label2id[str(r[campo_rotulo])]}

    def _collate(batch: list[dict[str, Any]]) -> dict[str, Any]:
        enc = tokenizer([b["texto"] for b in batch], truncation=True, padding=True, max_length=512, return_tensors="pt")
        enc["labels"] = torch.tensor([b["label"] for b in batch], dtype=torch.long)
        return enc

    loader_tr = DataLoader(_DS(treino), batch_size=batch_size, shuffle=True, collate_fn=_collate)
    loader_va = DataLoader(_DS(validacao), batch_size=batch_size, shuffle=False, collate_fn=_collate)
    opt = torch.optim.AdamW(model.parameters(), lr=lr)

    model.train()
    for _ in range(epocas):
        for batch in loader_tr:
            opt.zero_grad()
            out = model(**{k: v.to(device) for k, v in batch.items()})
            out.loss.backward()
            opt.step()

    model.eval()
    y_true: list[str] = []
    y_pred: list[str] = []
    with torch.no_grad():
        for batch in loader_va:
            labels = batch.pop("labels")
            logits = model(**{k: v.to(device) for k, v in batch.items()}).logits
            preds = logits.argmax(dim=-1).cpu().tolist()
            y_true.extend(id2label[int(i)] for i in labels.tolist())
            y_pred.extend(id2label[int(i)] for i in preds)

    metricas = metricas_classificacao(y_true, y_pred)
    comp = comparar_com_baseline(metricas["macro_f1"], metricas_baseline)

    destino = saida_dir / tarefa
    destino.mkdir(parents=True, exist_ok=True)
    if comp["superou_baseline"]:
        model.save_pretrained(str(destino))
        tokenizer.save_pretrained(str(destino))

    relatorio = {
        "modelo": modelo_base,
        "metodo": "lora",
        "tarefa": tarefa,
        "metricas_validacao": metricas,
        "comparacao_baseline": comp,
    }
    arq_rel = destino / "metricas_bertimbau.json"
    arq_rel.write_text(json.dumps(relatorio, indent=2, ensure_ascii=False), encoding="utf-8")

    registrar_mlflow(
        experimento=f"lexai-{tarefa}",
        nome_execucao=f"{tarefa}-bertimbau-lora",
        parametros={"modelo_base": modelo_base, "epocas": epocas, "lr": lr, "r": 8},
        metricas={
            "val_acuracia": metricas["acuracia"],
            "val_macro_f1": metricas["macro_f1"],
            "superou_baseline": 1.0 if comp["superou_baseline"] else 0.0,
        },
        artefatos=[arq_rel],
    )
    return relatorio


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Ajuste fino de BERTimbau com LoRA (só entra se vencer o baseline).")
    ap.add_argument("--tarefa", required=True)
    ap.add_argument("--treino", type=Path, required=True)
    ap.add_argument("--validacao", type=Path, required=True)
    ap.add_argument("--metricas-baseline", type=Path, default=None)
    ap.add_argument("--epocas", type=int, default=3)
    args = ap.parse_args(argv)

    res = treinar_bertimbau_lora(
        carregar_jsonl(args.treino),
        carregar_jsonl(args.validacao),
        tarefa=args.tarefa,
        metricas_baseline=args.metricas_baseline,
        epocas=args.epocas,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
