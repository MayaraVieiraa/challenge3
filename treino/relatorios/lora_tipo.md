# BERTimbau + LoRA contra o baseline — tipo de documento

Base `neuralmind/bert-base-portuguese-cased`, LoRA r=8 em query/value (298,757 parâmetros treináveis), 3 épocas, 256 tokens, device mps, lote completo; 6442 s de treino.

| Divisão | F1 macro | Acurácia | Fase trocada | ECE | Cobertura com abstenção |
|---|---:|---:|---:|---:|---:|
| validacao | 0.892 | 0.955 | 46 | 0.010 | 91.5% |
| teste | 0.882 | 0.950 | 63 | 0.011 | 91.7% |

Baseline TF-IDF + LR (validação): F1 macro 0.962.

**Decisão (regra 0004):** não promove — ganho de F1 macro -0.070 < 0.02 na validação.
