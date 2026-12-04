# Model card — motor de resposta multiagente (prompts v2)

- **Estágio:** em uso no app (`worker/pipelines.py` → `worker/evidencia/agentes/`).
- **Composição:** Triagem (regras) → Pesquisa → Análise (`analise/v2`) → Comunicação (`comunicacao/v2`) → Validação (regras + NLI), com [qwen3:8b](llm_qwen3_8b.md), [embeddings](embeddings.md), [reranker](reranker.md) e [verificador NLI](verificador_nli.md).
- **Uso pretendido:** explicar o documento enviado e perguntas de Direito do Trabalho, com o trecho que sustenta cada frase.
- **Fora do escopo:** aconselhar, prever resultado, calcular prazo do caso, consultar o processo da pessoa.
- **Métricas** (15 perguntas, 03/12): recusa correta 15/15; fonte esperada 9/11; 0 erros graves no proxy em 33 frases; cerca de 103 s por pergunta.
- **Teste de ponta a ponta (04/12, documento fictício):** análise do PDF em 96 s; perguntas em 71 a 125 s.
- **Erros observados em 04/12:** a resposta sobre o art. 477 citou só a multa administrativa em BTN, sem a multa devida ao empregado; "Devo recorrer?" devolveu uma frase só, depois de 4 removidas.
- **Limitações:** a verificação confirma que o trecho sustenta a frase, não que a resposta está completa.
- **Uso responsável (rascunho):** informação, não aconselhamento; aviso fixo e encaminhamento em toda resposta.
- **Aprovação da Curadoria:** pendente.
