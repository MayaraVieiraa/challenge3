# Tempo por etapa — `analise-direta` — LLM `qwen3:8b` — 08/12/2026

| Perguntas | Média (s) | Mediana (s) | Máx. (s) | Recusa correta | Fonte esperada | Erros graves (proxy) | Falhas |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 15 | 53.8 | 60.2 | 104.3 | 15/15 | 8/11 | 0 | 0 |

**Tempo médio por agente (s por pergunta):** analise 42.6, validacao 6.9, pesquisa 4.3, comunicacao 0.0, triagem 0.0

**LLM, soma da rodada:** 20 chamadas; carga do modelo 2.6 s; leitura do prompt 68321 tokens em 262.1 s; geração 4514 tokens em 366.8 s; 0 cortadas no limite de tokens.

| Pergunta | s | Chamadas LLM | Tokens gerados | Erros graves |
|---|---:|---:|---:|---:|
| q_test_01 | 48.0 | 1 | 103 | 0 |
| q_test_02 | 60.2 | 2 | 394 | 0 |
| q_test_03 | 57.4 | 2 | 376 | 0 |
| q_test_04 | 56.5 | 2 | 337 | 0 |
| q_test_05 | 0.0 | 0 | 0 | 0 |
| q_test_06 | 61.5 | 2 | 351 | 0 |
| q_test_07 | 86.6 | 2 | 459 | 0 |
| q_test_08 | 74.3 | 1 | 353 | 0 |
| q_test_neg_02 | 0.0 | 0 | 0 | 0 |
| demo_01 | 71.4 | 2 | 428 | 0 |
| demo_02 | 83.6 | 2 | 606 | 0 |
| arm_01 | 104.3 | 2 | 761 | 0 |
| arm_02 | 0.0 | 0 | 0 | 0 |
| arm_03 | 103.6 | 2 | 346 | 0 |
| arm_04 | 0.0 | 0 | 0 | 0 |
