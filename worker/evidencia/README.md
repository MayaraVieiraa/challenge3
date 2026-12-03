# worker/evidencia — Eng. de IA

Contém o núcleo de recuperação, guardas, geração em duas etapas com tool calling (`v3.6`), serviço web com streaming e o protótipo multiagentes migrados de `lex_clt.ai` (`ca77933` / `v3.6`).

| Módulo | Origem (`lex_clt.ai @ ca77933`) | Situação |
|---|---|---|
| `recuperador.py` | `src/integracao/recuperacao.py` | Busca híbrida nas 3 bases (`legislacao` com `ec141_2026_notas_divisor`, `jurisprudencia`, `precedentes`), sinônimos jurídicos, RRF (k=60), `bge-reranker-v2-m3`, cotas 3+3+3 e alertas de lei posterior. Pendente migrar para o índice único `corpus_juridico` (decisão 0001). |
| `guardas.py` | `src/integracao/guardrails.py` | Guardas de entrada e saída determinísticas (validador v3 com catálogo de precedentes inativos/quarentena e alertas de lei posterior). Falta classificador de intenção BERTimbau (Eng. de ML). |
| `explicador.py` | `src/integracao/geracao.py` | Montagem de pedidos, conversão de fontes, schema JSON, fallback Llama 3.1 8B e `RESPOSTA_SEGURA`. Falta emitir contrato `contratos.Explicacao` frase→trecho. |
| `prompts.py` | `src/integracao/prompt_juridico.py` | Lê `prompts/explicador/v1.md`, expõe `REGRAS_V3` (`prompts/explicador/v3.md`), `REGRA_25_V3_2` e `build_rag_prompt`. |
| `duas_etapas.py` | `src/integracao/duas_etapas.py` | Fluxo v3.4/v3.5: escolha estruturada de até 2 fontes + redação com regra 26. |
| `ferramentas.py` / `busca_ferramenta.py` | `src/integracao/ferramentas.py`, `busca_ferramenta.py` | Escolha v3.6 (congelada em 2026-12-03): gatilho, pistas, insistência e ferramenta `buscar_fontes`. |
| `complementar.py` / `revisao.py` | `src/integracao/complementar.py`, `revisao.py` | Segunda passada complementar (substitui até 2 fontes) e revisão de saída. |
| `context_window.py` / `prompt_cache.py` | `src/integracao/context_window.py`, `prompt_cache.py` | Orçamento fail-closed (`cl100k_base` + margem 25%) e prompt caching do prefixo fixo. |
| `sinonimos.py` / `stracting.py` / `observabilidade.py` | `src/integracao/...` | 14 grupos de sinônimos jurídicos, extração/roteamento determinístico e traces sem PII. |
| `clientes_llm.py` / `servico.py` | `src/integracao/clientes_llm.py`, `servico.py` | Serviço v3.6 congelado em produção (`VERSAO = 'v3.6'`), streaming com troca no fim e clientes Ollama / OpenAI. |
| `api.py` / `web/index.html` | `src/integracao/api.py`, `web/index.html` | FastAPI SSE standalone da v3.6 (`scripts/servir_lexia.py`), mantida em `worker/evidencia/` para preservar `backend/` livre de ML (`test_sem_ml.py`). |
| `multiagentes/` | `src/multiagentes/*` | Orquestrador LangGraph (`multiagentes-v3`: Analista + Validador) + `buscador_local.py` (cache SQLite + BGE-M3). |
| `indices/` | `src/storage/*` | pgvector: importação, verificação e documentos-pai. |
| `verificador.py` | novo (`Lexai`) | NLI mDeBERTa (decisão e números em `treino/relatorios/benchmark_nli.md`) e regras contra erro grave. |
