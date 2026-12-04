# worker/evidencia — Evidências e explicações

| Módulo | Função |
|---|---|---|
| `recuperador.py` | Busca híbrida BGE-M3 + léxico IDF, fusão RRF (k=60) e reranking com cotas por fonte. O padrão consulta legislação, jurisprudência e precedentes do TST; `configuracao_duas_bases()` preserva a configuração histórica de duas fontes. |
| `guardas.py` | Guardas determinísticas de entrada e saída. O validador v3 acrescenta verificações de normas citadas e alertas de precedentes; as heurísticas não substituem revisão humana. |
| `explicador.py` | Montagem de pedidos com saída estruturada e fontes; revisão da resposta e fallback entre LLMs, com resposta segura se ambas falharem. |
| `prompt_juridico.py`, `prompts.py` | Montagem dos prompts jurídicos versionados e carregamento de prompts com seus hashes. |
| `indices/` | Integração pgvector, validação de vetores e expansão de documentos-pai. |
| `langgraph/` | Implementação multiagente baseada em LangGraph, com seus contratos, ferramentas e CLI. |
| `agentes/` | Protótipo multiagente alternativo, importado do repositório final. |
| `context_window.py`, `observabilidade.py`, `revisao.py`, `stracting.py` | Capacidades de contexto, observabilidade, revisão e extração estruturada. |
| `worker/ingestao/corpus_juridico.py` | Ingestão de lotes, regressão de recuperação e promoção de versão após aprovação da Curadoria. |
