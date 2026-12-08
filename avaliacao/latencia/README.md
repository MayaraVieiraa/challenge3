# Tempo por etapa no M4 (08/12/2026)

`python -m avaliacao.latencia.medir --rotulo <nome>` roda o sistema completo (RAG + reranker + verificador, `qwen3:8b`)
nas 15 perguntas da demo e grava, por pergunta, o tempo de cada agente e o que o Ollama devolve em cada chamada:
carga, leitura do prompt e geração.

## Onde estava o tempo (`2026-12-08_antes`)

- 70,5 s por pergunta em média; mediana 86,8 s; máximo 165,6 s. 15/15 recusas corretas, 9/11 fontes esperadas, 0 erro grave.
- **Geração: 62% do tempo** (10.066 tokens a 15,3 tokens/s). Leitura do prompt: 24%. Carga do modelo: desprezível.
- Em 7 das 11 perguntas respondidas a Validação devolveu frases, e a 2ª rodada **reescrevia a explicação inteira**:
  Análise e Comunicação de novo, com cerca de 280 tokens cada. As frases já aprovadas voltavam com outras palavras e
  muitas eram reprovadas e cortadas.

## O que mudou

| Mudança | Onde | Efeito |
|---|---|---|
| Na 2ª rodada a LLM reescreve só as frases reprovadas; as aprovadas ficam como a Validação aprovou | `worker/evidencia/agentes/analise.py` | menos tokens e menos frases perdidas |
| A Comunicação não readapta frase já adaptada na mesma tarefa | `worker/evidencia/agentes/comunicacao.py` | a 2ª rodada só adapta as novas |
| Limite de saída por tipo de resposta (900 tokens; máximo observado: 580) | `worker/evidencia/agentes/llm.py` | corta a repetição sem fim, que já levou uma resposta a 1.500 tokens |
| `keep_alive` (`LLM_KEEP_ALIVE`, padrão 1h) e aquecimento ao subir o worker (`WORKER_AQUECER`) | `llm.py`, `worker/main.py` | a 1ª pergunta depois de uma pausa não recarrega o modelo (~12 s) |

## Resultado (`2026-12-08_depois`)

| | Antes | Depois |
|---|---:|---:|
| Tokens gerados nas 15 perguntas | 10.066 | 8.862 (−12%) |
| Frases verificadas entregues | 38 | 53 |
| Fonte esperada citada | 9/11 | 10/11 |
| Erros graves (proxy) / recusas corretas | 0 / 15 | 0 / 15 |

Nas perguntas com 2ª rodada a geração caiu de 23% a 38% (ex.: `arm_03` 1.027 → 639 tokens).

**Ressalva:** a rodada "depois" foi feita com o Mac na bateria, e a geração caiu de 15,3 para 11,1 tokens/s; por isso
os segundos dessa rodada não são comparáveis e a comparação usa tokens. Na tomada, a mesma redução de tokens equivale a
cerca de 12% menos tempo de geração.

**O que sobra:** a velocidade de geração do `qwen3:8b` no M4. Ganho maior pede um modelo menor ou juntar Análise e
Comunicação numa chamada; as duas mudam a resposta e exigem nova avaliação (trabalho futuro no relatório final).

## Análise direta para o público (`2026-12-08_analise-direta`, `LEXAI_ANALISE_DIRETA=1`, na tomada)

A Análise escreve já para o público (`analise/v3`) e a Comunicação não chama a LLM, como na geração em duas etapas
do lex_clt.ai.

| | Depois (bateria) | Análise direta (tomada) |
|---|---:|---:|
| Chamadas à LLM | 32 | 20 |
| Tokens gerados | 8.862 | 4.514 (−49%) |
| Média por pergunta respondida | 121,2 s (96,2 s na rodada "antes", na tomada) | 73,4 s |
| Pior pergunta | 185,1 s | 104,3 s |
| Frases verificadas entregues | 55 | 33 |
| Fonte esperada citada | 10/11 | **8/11** |
| Erros graves (proxy) / recusas corretas | 0 / 15 | 0 / 15 |

**Decisão: não promovida; a chave segue desligada.** O tempo cai cerca de 24% contra a rodada "antes" (também na
tomada), mas a fonte esperada cai de 10/11 para 8/11 e as frases entregues de 55 para 33 (`arm_01` ficou sem nenhuma).
Ao simplificar na mesma chamada, a frase se afasta do texto da fonte e a Validação (NLI) a corta. A Comunicação
separada reescreve uma frase que já passou pela Análise com a fonte à vista, e a Validação confere a versão final.
Fica como alternativa para um modelo maior ou para um verificador que compare a frase simplificada com a original.
