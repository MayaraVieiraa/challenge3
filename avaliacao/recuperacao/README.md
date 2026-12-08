# Recuperação reproduzida no Challenge 3 (08/12/2026)

`uv run --group worker --group treino python -m treino.benchmark_rerankers --rerankers BAAI/bge-reranker-v2-m3 --sem-mlflow`
no MacBook M4, com o reranker em uso. As métricas de relevância são **idênticas** às de 24/11
(`treino/relatorios/benchmark_rerankers.md`), nas duas divisões:

| Teste congelado (9 perguntas) | nDCG@5 | Recall@3 | MRR@10 |
|---|---:|---:|---:|
| palavra-chave | 0,419 | 0,429 | 0,387 |
| denso (BGE-M3) | 0,947 | 1,000 | 0,929 |
| híbrido (RRF) | 0,950 | 0,929 | 0,929 |
| **híbrido + bge-reranker-v2-m3 (em uso)** | **0,956** | **1,000** | **0,929** |

A latência do reranker subiu de 2,6 s para 5,4 s por pergunta porque a rodada foi feita na bateria; não muda a
escolha. Limitação que continua: a relevância é provisória (2 referências aprovadas por pergunta, em legislação), e o
gabarito de jurisprudência ainda depende da Curadoria.

As perguntas sem resposta na base são tratadas no sistema completo: o Agente de Pesquisa marca "sem fonte segura" e a
Validação pede nova busca ou avisa (testes em `tests/agentes/`; na rodada de 08/12, 15/15 recusas corretas).
