# Atualizações dos repositórios Femma e Laysa

Conferência feita em 03/12/2026 para atualizar a pasta local do Challenge 3.

## Atualizações importadas do repositório Femma

Origem: [femathrl0/Lexai](https://github.com/femathrl0/Lexai), branch `main`.

- **Índice jurídico único:** adiciona ingestão por lote, versão candidata, teste de regressão
  da recuperação e promoção somente após aprovação da Curadoria. A fila não promove uma
  versão automaticamente. Entraram `worker/ingestao/corpus_juridico.py`, ajustes em
  `worker/pipelines.py` e nos buscadores, além dos testes correspondentes.
  [Commit](https://github.com/femathrl0/Lexai/commit/a56c1a951214fb6aa3dcc64bd02c0ced6a16ab99)
- **Avaliação da recuperação de jurisprudência:** inclui uma bateria exploratória de 16
  perguntas e resultados para RRF e reranker. O relatório registra MRR@10 de 0,85–0,86 e
  a súmula esperada entre os candidatos em 16/16 perguntas.
  [Commit](https://github.com/femathrl0/Lexai/commit/e00be30)
- **Comparação LLM × RAG:** adiciona relatório e resultados da bateria de 15 perguntas.
  Na configuração completa, Qwen3 8B teve 15/15 decisões de recusa corretas, zero erros
  graves pelo proxy automático e citou a fonte esperada em 9/11 perguntas.
  [Relatório local](../avaliacao/configuracoes/relatorio_semana3.md) ·
  [Commit](https://github.com/femathrl0/Lexai/commit/2f81447)
- **Critérios de escolha de reranker e LLM:** registra critérios de qualidade, segurança,
  fidelidade e custo.
  [Decisão local](decisoes/0016-criterios-reranker-e-llm.md)
- **Confiabilidade da avaliação e operação:** passa a contar saída fora do contrato e
  timeout de 300 segundos como falha, e atualiza o caminho monitorado pelo Airflow local.
  [Avaliador](../avaliacao/configuracoes/rodar.py) ·
  [Commit de avaliação](https://github.com/femathrl0/Lexai/commit/99030ee) ·
  [Commit de operação](https://github.com/femathrl0/Lexai/commit/70aa0d7)

Os testes focados importados passaram: **6 passed, 3 skipped**.

## Atualizações encontradas no repositório Laysa

Origem: [paiva-l/lex_clt.ai](https://github.com/paiva-l/lex_clt.ai), branch `main`.

- **v3.6 congelada:** substitui a v3.5 como versão congelada e registra a insistência em
  buscar fontes antes de declarar que a base não cobre a pergunta.
  [Commit](https://github.com/paiva-l/lex_clt.ai/commit/ca7793342f6fbe2ff14e4246ed06c03053c411d9)
- **Busca por ferramenta medida no Kaggle:** adiciona tool calling, gatilhos de busca e
  resultados de comparação da nova estratégia.
  [Experimento](https://github.com/paiva-l/lex_clt.ai/commit/cc343a1) ·
  [Medição de insistência](https://github.com/paiva-l/lex_clt.ai/commit/f702ce8)
- **Cache do prefixo de prompt:** adiciona suporte para cache implícito, por chave ou
  explicitamente marcado, conforme o provedor.
  [Commit](https://github.com/paiva-l/lex_clt.ai/commit/c899126)
- **Serviço de produção:** inclui API, streaming e troca de versão no fim da resposta.
  [Documentação de produção](https://github.com/paiva-l/lex_clt.ai/blob/main/docs/servico_producao.md) ·
  [Commit](https://github.com/paiva-l/lex_clt.ai/commit/1912efd)

### Por que o código da Laysa não foi copiado nesta atualização

A branch atual do Challenge 3 mantém a aplicação em `worker/evidencia/`, `backend/` e
`frontend/`; o `main` da Laysa reorganizou a integração para `src/integracao/` e adicionou
um serviço próprio. O teste de merge direto encontrou conflitos em documentação, notebooks,
testes e caminhos renomeados. Copiar essa implementação em paralelo criaria uma segunda
arquitetura sem integrá-la à aplicação atual.

As atualizações da Laysa ficam registradas aqui como referência, mas a v3.6, o cache de
prompt e o serviço de produção **ainda precisam de uma portabilidade seletiva** para os
módulos atuais, com testes de regressão antes de serem considerados parte do Challenge 3.
