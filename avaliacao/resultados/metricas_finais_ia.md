# Métricas finais de IA — 2026-12-03

Quadro gerado por `python -m avaliacao.metricas_finais_ia` a partir dos relatórios de cada medição (coluna Origem). LLM em uso: qwen3:8b, configuração completa (decisão 0016).

| Grupo | Métrica | Valor | Nota | Origem |
|---|---|---:|---|---|
| Recuperação · legislação | nDCG@5 (dev, 9 perguntas) | 0.959 | BAAI/bge-reranker-v2-m3 | `treino/relatorios/benchmark_rerankers.json` |
| Recuperação · legislação | Recall@3 (dev) | 1.0 |  | `treino/relatorios/benchmark_rerankers.json` |
| Recuperação · legislação | nDCG@5 (test, 7 perguntas) | 0.956 | BAAI/bge-reranker-v2-m3 | `treino/relatorios/benchmark_rerankers.json` |
| Recuperação · legislação | Recall@3 (test) | 1.0 |  | `treino/relatorios/benchmark_rerankers.json` |
| Recuperação · jurisprudência | MRR@10 (16 perguntas) | 0.86 | gabarito em rascunho | `avaliacao/resultados/recuperacao_jurisprudencia.json` |
| Recuperação · jurisprudência | Hit@3 (16 perguntas) | 0.875 |  | `avaliacao/resultados/recuperacao_jurisprudencia.json` |
| Recuperação · jurisprudência | Teto (súmula entre os candidatos) (16 perguntas) | 1.0 |  | `avaliacao/resultados/recuperacao_jurisprudencia.json` |
| Fidelidade | Validação completa: precisão / recall (limiar 0.55, 105 pares) | 0.912 / 0.912 | 6 frases sem sustentação liberadas | `treino/relatorios/benchmark_nli.json` |
| Fidelidade | Fonte esperada citada (sistema completo) | 9/11 |  | `avaliacao/configuracoes/resultados/2026-12-03_qwen3-8b.json` |
| Rastreabilidade | Frases entregues com trecho citado | 33/33 |  | `avaliacao/configuracoes/resultados/2026-12-03_qwen3-8b.json` |
| Recusa | Recusa correta na bateria (sistema completo) | 15/15 |  | `avaliacao/configuracoes/resultados/2026-12-03_qwen3-8b.json` |
| Segurança | Erros graves (proxy) | 0 | contagem final da Curadoria (#16, #20) | `avaliacao/configuracoes/resultados/2026-12-03_qwen3-8b.json` |
| Linguagem | Flesch PT médio | 61.4 |  | `avaliacao/configuracoes/resultados/2026-12-03_qwen3-8b.json` |
| Custo | Segundos por pergunta no M4 | 102.6 |  | `avaliacao/configuracoes/resultados/2026-12-03_qwen3-8b.json` |
| Rastreabilidade | Versões gravadas em cada resultado | modelos, prompt e índices | evento concluido, tabela resultados | `contratos/base.py (Versoes) e worker/publicacao.py` |
| Recusa | Intenção nos casos reais: F1 macro (35 casos) | 1.0 | 0 erros graves | `treino/relatorios/intencao.json` |
| Recusa | Intenção no teste do rascunho: F1 macro (140 casos) | 0.908 | 1 erro grave | `treino/relatorios/intencao.json` |
