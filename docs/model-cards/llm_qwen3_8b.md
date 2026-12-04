# Model card — LLM `qwen3:8b` (Ollama, Q4_K_M)

- **Estágio:** em uso no sistema multiagente (`LLM_MODELO`, padrão `qwen3:8b`). Pesos de terceiros, sem ajuste fino.
- **Uso pretendido:** redigir e simplificar frases a partir de trechos recuperados, com saída estruturada.
- **Fora do escopo:** responder sem fonte; decidir tipo de documento, fase ou resultado (isso é de regras); aconselhar.
- **Dados de avaliação:** 15 perguntas da demo, em rascunho (`avaliacao/agentes/perguntas_demo.jsonl`).
- **Baseline comparado:** `gemma3:4b`, eliminado por falha operacional (decisão 0016).
- **Métricas** ([relatório da semana 3](../../avaliacao/configuracoes/relatorio_semana3.md), 03/12): sozinha, recusa correta 11/15, fonte esperada 6/11 e 117 de 117 frases sem fonte; no sistema completo, 15/15, 9/11 e 0 de 33 erros graves no proxy automático.
- **Erros graves encontrados:** sozinha, responde o que deveria recusar. O proxy automático só olha regras de superfície (ver a revisão de 04/12 sobre a multa do art. 477).
- **Memória e latência no M4:** 7,31 GB; cerca de 12 tokens/s; cerca de 100 s por pergunta no sistema completo.
- **Limitações:** 15 perguntas não separam configurações próximas.
- **Uso responsável (rascunho):** nunca usar a saída sem os portões de fonte, guardas e verificador.
- **Aprovação da Curadoria:** pendente.
