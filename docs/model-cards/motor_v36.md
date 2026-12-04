# Model card — motor de resposta v3.6 (serviço LexIA)

- **Estágio:** versão congelada em 03/12 (`worker/evidencia/versao_congelada.json`); servido por `scripts/servir_lexia.py`. A v3.5 continua reproduzível.
- **Composição:** busca nas 3 bases → escolha de até 2 fontes (com a ferramenta `buscar_fontes` quando há gatilho) → redação em streaming → validador v3 → segunda passada → fallback → resposta segura.
- **Modelos:** o registro congelado usa `qwen3:8b-q8_0`; o fallback é o Llama 3.1 8B. A q8_0 não cabe no orçamento de memória do worker no M4 (`.env.example`).
- **Uso pretendido:** perguntas gerais de Direito do Trabalho com fontes.
- **Fora do escopo:** aconselhar, consulta individual (há campo próprio de consulta processual), outra jurisdição.
- **Métricas** (registro da versão): aprovadas na 1ª passada, 96/111 e 19/20 no conjunto externo, empate com a v3.5.
- **Limitações:** promovida antes do juiz Gemma 27B; segunda passada e fallback não medidos com a v3.6. O texto aparece antes de validado e pode ser retirado.
- **Uso responsável (rascunho):** a retirada do texto precisa ficar explícita para a pessoa.
- **Aprovação da Curadoria:** pendente.
