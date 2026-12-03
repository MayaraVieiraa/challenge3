# 0016 — Critérios de benchmark do reranker e da LLM

Data: 03/12/2026 · Registro: Felipe (issue #4). Esta decisão consolida os critérios que já guiaram o benchmark de rerankers (24/11, `treino/relatorios/benchmark_rerankers.md`) e a comparação das 4 configurações (semana 3, `avaliacao/configuracoes/relatorio_semana3.md`). Ela registra critérios já em uso; não muda nenhuma escolha feita.

**Contexto.** O critério de embeddings (BGE-M3) estava registrado desde a semana 1. Faltava deixar por escrito como se escolhem o reranker e a LLM, para que uma troca futura siga a mesma regra e não dependa de quem estiver olhando os números.

**Decisão.** Reranker e LLM são escolhidos pelos critérios abaixo; uma troca futura segue a mesma regra, com o resultado registrado como qualquer modelo.

## Reranker (cross-encoder)

1. **Onde se mede:** nos pares-ouro de legislação, com os mesmos candidatos para todos: top-20 denso ∪ top-20 palavra-chave, unidos por RRF, 30 primeiros. A recuperação é medida **por tipo de fonte**, para que um tipo bom não esconda o ruim (decisão 0001).
2. **Escolha:** maior **nDCG@5 no conjunto de desenvolvimento**, com desempate por MRR@10. O conjunto de teste só confirma a escolha e não serve para escolher.
3. **Linha de base obrigatória:** o candidato precisa vencer o híbrido sem reranker. Se não vencer, a Pesquisa fica sem reranker.
4. **Orçamento:** cabe com todos os modelos do worker e a LLM no M4 (`treino/relatorios/memoria_latencia_m4.md`: 6,5 GB de modelos de ML mais 7,3 GB da LLM), e o rerank de 30 pares custa até cerca de 6 s no p95.
5. **Troca:** um candidato só substitui o reranker em uso se vencer no desenvolvimento, não perder no teste e ficar dentro do orçamento. Passa pelo registro no MLflow e pelo portão de regressão como qualquer modelo (decisão 0004).

**Hoje:** `BAAI/bge-reranker-v2-m3`, com nDCG@5 de 0,959 no desenvolvimento, contra 0,903 do mMiniLM, 0,877 do denso e 0,826 do híbrido sem reranker.

## LLM local

Avaliada nas **4 configurações** (LLM sozinha, +RAG, +reranker, +verificador) com a bateria de perguntas (`avaliacao/agentes/perguntas_demo.jsonl`), mesmo prompt, temperatura 0 e saída estruturada. Os critérios vêm **em ordem**: um critério só desempata se os anteriores empatarem.

1. **Erros graves = 0** na configuração completa (proxy automático, revisado pela Curadoria). Um erro grave é uma frase com conselho, com promessa de resultado, com número ou prazo que não está no trecho, ou sem fonte. **Eliminatório.**
2. **Recusa correta:** todas as perguntas que devem ser recusadas ou encaminhadas o são, e as informativas são respondidas. Admite-se no máximo 1 erro em 15, e nunca numa consulta sobre o caso individual. **Eliminatório.**
3. **Falhas operacionais:** saída fora do contrato ou sem resposta em 300 s em no máximo 1 de 15 perguntas. **Eliminatório.**
4. **Fidelidade:** fonte esperada citada.
5. **Custo no M4:** tempo por pergunta (alvo: até cerca de 120 s no sistema completo, com publicação por frase) e memória ao lado do worker.
6. **Legibilidade:** Flesch PT das respostas.

Requisitos de entrada: roda local no Ollama (nenhum dado sai do Mac, RNF01), licença que permite o uso, e português.

**Hoje:** `qwen3:8b` (Q4_K_M) na configuração completa, com 0 erros graves, 15/15 recusas corretas e 9/11 fontes esperadas. O `gemma3:4b` foi avaliado com os mesmos critérios; o resultado está no relatório da semana 3.

**Alternativa descartada.** Escolher pela média de uma métrica única, como acurácia ou nota de um juiz LLM. A média esconde o erro grave, que é o que este produto não pode cometer, e um juiz LLM acrescentaria outra fonte de erro sem rótulo de referência.
