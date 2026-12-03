# Benchmark do verificador NLI nos pares-ouro

105 pares de `avaliacao/pares_ouro/verificador_v1.jsonl` (sha256 `0e7cc925b9ce…`; 68 sustenta, 24 contradiz, 13 nao_trata). Mesmo julgamento da Validação (melhor janela). Limiar em uso: **0.55**. Device: mps. **Rótulos em rascunho**: aguardam o aceite da Curadoria.

| Candidato | F1 macro (3 classes) | Só NLI no limiar em uso (P / R) | Validação completa no limiar em uso (P / R) | Limiar do portão (P / R) | Adversarial (P / R) | Contradições liberadas | Latência mediana/par | Parâmetros |
|---|---:|---|---|---|---|---:|---:|---:|
| `baseline_sobreposicao_lexical` | 0.373 | 0.651 / 0.603 | 0.732 / 0.603 | 0.65 (0.791 / 0.5) ⚠️ | 0.333 / 0.875 | 14 | — ms | — M |
| `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli` | 0.673 | 0.816 / 0.912 | 0.912 / 0.912 | 0.55 (0.912 / 0.912) | 0.583 / 0.875 | 5 | 886 ms | 278.8 M |
| `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7` | 0.632 | 0.869 / 0.779 | 0.898 / 0.779 | 0.5 (0.902 / 0.809) | 0.6 / 0.75 | 4 | 1120 ms | 278.8 M |
| `MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli` | 0.578 | 0.852 / 0.765 | 0.927 / 0.75 | 0.35 (0.905 / 0.838) | 0.714 / 0.625 | 2 | 56 ms | 107.0 M |

⚠️ = nenhum limiar atinge precisão 0,90; mostrado o de maior precisão.

Regra de troca (decisão 0004): o candidato só substitui o verificador em uso se tiver precisão ≥ 0,90 na Validação completa com recall maior, sem liberar mais contradições, e couber no orçamento de memória do worker (`treino/relatorios/memoria_latencia_m4.md`).
