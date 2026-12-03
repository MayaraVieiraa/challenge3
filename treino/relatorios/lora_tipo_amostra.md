# BERTimbau + LoRA contra o baseline — tipo de documento

Base `neuralmind/bert-base-portuguese-cased`, LoRA r=8 em query/value (298,757 parâmetros treináveis), 1 épocas, 256 tokens, device mps, amostra de 200 por divisão; 31 s de treino.

| Divisão | F1 macro | Acurácia | Fase trocada | ECE | Cobertura com abstenção |
|---|---:|---:|---:|---:|---:|
| validacao | 0.144 | 0.240 | 111 | 0.010 | 0.5% |
| teste | 0.158 | 0.234 | 122 | 0.017 | 1.0% |

Baseline TF-IDF + LR (validação): F1 macro 0.962.

**Decisão (regra 0004):** não promove — rodada de fumaça (--amostra 200); ganho de F1 macro -0.818 < 0.02 na validação.
