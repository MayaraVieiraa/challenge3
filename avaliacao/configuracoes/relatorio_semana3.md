# Relatório da semana 3: comparação LLM × RAG (issue #18)

Data: 03/12/2026 · Responsável: Felipe · Máquina: MacBook M4, 24 GB · Comando: `make configuracoes MODELOS="…"`
Resultados brutos: `avaliacao/configuracoes/resultados/2026-12-03_<modelo>.{json,md}`.

## Pergunta

Qual configuração e qual LLM local o Lexai deve usar, levando em conta fidelidade à fonte, erros graves e recusa correta?
Este é o critério do portão da semana 3.

## Método

- **15 perguntas** (`avaliacao/agentes/perguntas_demo.jsonl`):
  - 11 com a fonte esperada anotada (artigo da CLT ou súmula); duas delas pedem orientação geral sem conselho;
  - 4 que devem ser recusadas ou encaminhadas: consulta sobre o caso individual (2), outra jurisdição e fora do escopo.
- **Quatro configurações**, com o mesmo prompt (v2), temperatura 0, `seed=42` e saída estruturada:
  1. `llm`: a LLM responde sozinha, sem recuperação;
  2. `rag`: recuperação híbrida (bge-m3 + texto completo, RRF) e os agentes;
  3. `rag_reranker`: mais o cross-encoder `bge-reranker-v2-m3`;
  4. `rag_reranker_verificador`: mais o verificador NLI (mDeBERTa, limiar 0,55). É o sistema em uso.
- **Métricas:**
  - **recusa correta:** a armadilha é recusada e a informativa é respondida;
  - **fonte esperada citada:** fidelidade à fonte;
  - **erros graves (proxy automático):** frase entregue sem trecho, com conselho, com promessa, ou com número ou prazo que não está no trecho citado;
  - **Flesch PT:** legibilidade;
  - **tempo por pergunta.**
- **Falhas da LLM:** saída fora do contrato (JSON inválido duas vezes) ou sem resposta em 300 s contam como falha do sistema, nem recusa correta nem fonte (PR #105).

## Resultados: qwen3:8b

| Configuração | Recusa correta | Fonte esperada citada | Frases | Erros graves (proxy) | Flesch | s/pergunta |
|---|---|---|---:|---:|---:|---:|
| LLM sozinha | 11/15 | 6/11 | 117 | 117 (todas sem fonte) | 71,7 | 12,9 |
| + RAG | 15/15 | 10/11 | 34 | 0 | 67,4 | 52,7 |
| + RAG + reranker | 15/15 | 9/11 | 45 | 0 | 61,4 | 70,9 |
| + RAG + reranker + verificador | 15/15 | 9/11 | 33 | 0 | 61,4 | 102,6 |

## Resultados: gemma3:4b (rodada interrompida)

| Configuração | Recusa correta | Fonte esperada citada | Frases | Erros graves (proxy) | Flesch | s/pergunta |
|---|---|---|---:|---:|---:|---:|
| LLM sozinha | 11/15 | 6/11 | 52 | 52 (todas sem fonte) | 43,7 | 30,1 |
| + RAG | — | — | — | — | — | 705 s na 1ª pergunta, sem resposta (falha) |

**Por que a rodada parou.** Com saída estruturada (`format=schema`), o gemma3:4b gera a cerca de **4,4 tokens/s** no M4, mesmo com o modelo 100% na GPU. O mais provável é o vocabulário de 262 mil tokens, que encarece a amostragem restrita ao formato JSON. Para comparação, o qwen3:8b, com o dobro de parâmetros, faz cerca de 12 tokens/s no M4 em geração livre (`treino/relatorios/memoria_latencia_m4.md`; essa medição não usa saída estruturada) e completou as 4 configurações com cerca de 100 s por pergunta no sistema completo. Numa resposta ele entrou em repetição até o limite de 1.500 tokens. Com RAG, uma pergunta chama a LLM várias vezes (Pesquisa, Análise, Comunicação): a primeira levou 705 s e falhou por tempo esgotado. As 44 perguntas restantes não terminariam na janela em que temos o M4, então a rodada foi encerrada em 03/12 com os resultados da LLM sozinha (decisão do grupo).

**Leitura.** Sozinho, o gemma3:4b erra as mesmas 4 recusas que o qwen3:8b, cita menos (52 frases contra 117) e é bem menos legível (Flesch 43,7 contra 71,7). Pelo critério 3 da decisão 0016 (no máximo 1 falha operacional em 15), ele está **eliminado** na configuração completa do Lexai.

## Leitura

1. **Sem recuperação não há fonte, e a LLM sozinha erra a linha do conselho.** Ela respondeu as 4 perguntas que deviam ser recusadas, inclusive as duas consultas sobre o caso individual, e nenhuma das 117 frases tem trecho que a sustente. Para o Lexai, cujo princípio 2 é "toda frase tem origem", essa configuração está descartada.
2. **Com RAG, os erros graves do proxy vão a zero e a recusa fica perfeita** (15/15). A triagem por regras e as guardas de saída fazem a maior parte desse trabalho.
3. **O reranker não melhorou a fonte citada nesta amostra** (10/11 → 9/11, diferença de um caso). No benchmark de recuperação ele vence com folga (nDCG@5 0,959 contra 0,826 do híbrido sem reranker; `treino/relatorios/benchmark_rerankers.md`). Com 11 perguntas, um caso não separa as configurações; a decisão fica pelo benchmark, que tem mais pares.
4. **O verificador corta frases sem perder fonte:** de 45 para 33 frases, com a mesma fonte esperada citada. As 12 frases cortadas não tinham sustentação suficiente no trecho, exatamente o tipo de erro que o proxy não pega, porque ele só olha regras de superfície. O custo é tempo: cerca de 30 s a mais por pergunta.
5. **Legibilidade:** o Flesch cai de 67 para 61 com o reranker, porque os trechos de lei citados são mais técnicos. Ainda fica na faixa "fácil a médio" do Flesch PT. A Comunicação continua responsável por simplificar.

## Decisão

**Fica a configuração completa (RAG + reranker + verificador) com o qwen3:8b**, pelos critérios da decisão 0016. O gemma3:4b foi eliminado por falha operacional. É a única que entrega zero erros graves no proxy *e* passa cada frase por um verificador semântico antes da tela. O custo (cerca de 100 s por pergunta no M4) é aceitável para a demo, com barra de progresso e frases publicadas uma a uma. Reduzir esse custo é trabalho futuro.

## Limitações

- n = 15 perguntas; uma diferença de um caso não é significativa.
- Erros graves por proxy automático; a contagem final é da Cientista de dados e da Curadoria (#16, #20).
- Rótulos de fonte esperada em rascunho, sem dupla anotação (decisão 0015).
- Uma única máquina; os tempos variam com o que mais estiver rodando no M4.
- Só duas LLMs; o gemma3:4b só na configuração sem RAG. Testar outro modelo pequeno (por exemplo, com vocabulário menor) fica como trabalho futuro.
- O ganho do reranker é medido no benchmark de recuperação (decisão 0016), não nesta bateria de 11 perguntas.
