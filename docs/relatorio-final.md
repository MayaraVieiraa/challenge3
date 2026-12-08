# Relatório final — Lexai

Residência em IA · Desafio 2 (direitos trabalhistas) · Entrega final em 11/12/2026
Equipe: Felipe (ML, IA, MLOps e portões), Davi (software e dados), Laysa (Cientista de dados e Curadoria jurídica). Mayara e João estão ausentes (decisão 0015).

> **Estado deste documento (03/12):** rascunho v0, escrito por Felipe. As seções 4, 9 e 12 têm partes marcadas **[Davi]** e **[Laysa]** para o dono escrever. Os números citados vêm dos relatórios no repositório, com o caminho ao lado; os que mudarem na rodada final de 08/12 são atualizados pelo `python -m avaliacao.metricas_finais_ia`. A Laysa faz a revisão jurídica até 10/12 (#48).

## 1. Resumo

O Lexai lê o documento que o trabalhador recebeu (PDF do PJe ou foto do papel) e explica, em linguagem simples, o que ele decidiu, em que fase o processo está e o que costuma vir depois. **Cada frase mostra o trecho do documento, da lei ou da súmula que a sustenta**, e o sistema não diz o que a pessoa deve fazer.

**Resultado principal.** Na comparação das quatro configurações com o qwen3:8b (15 perguntas, `avaliacao/configuracoes/relatorio_semana3.md`):
- **LLM sozinha:** respondeu as 4 perguntas que deviam ser recusadas, e nenhuma das 117 frases teve fonte.
- **Sistema completo** (RAG + reranker + verificador): 15 de 15 recusas corretas, 0 erros graves no proxy automático e 33 de 33 frases com o trecho citado, ao custo de cerca de 100 s por pergunta no MacBook M4.

O que tem resposta certa (tipo de documento, fase, resultado de cada pedido, intenção da pergunta) é decidido por regras medidas, não pela LLM. Em todas as comparações, as regras venceram ou empataram com os modelos treinados.

## 2. Problema, pessoas e escopo

**Pergunta essencial:** como a IA pode ajudar trabalhadores a compreender seus processos trabalhistas, identificar a fase atual, entender os fundamentos das decisões e conhecer os possíveis próximos passos, de forma acessível, confiável e sem substituir a orientação jurídica profissional?

**Personas:**
- **Ana**, 42 anos, comércio, pouco contato com o mundo jurídico;
- **Rafael**, 29 anos, serviços, sem advogado acompanhando;
- **Mariana**, 35 anos, advogada trabalhista que quer explicar melhor aos clientes.

**Escopo:** Justiça do Trabalho, com o TRT-10 como piloto.
- **Dentro:** explicação do documento enviado, fase, próximos passos possíveis, provas que costumam aparecer, perguntas sobre o documento e sobre a lei.
- **Fora:** consulta automática ao PJe, previsão de quem ganha, redação de peças e aconselhamento sobre o caso. Explicar é informação; dizer o que fazer é consultoria, e esse limite é o que as guardas protegem.

**[Laysa]** Um parágrafo sobre a linha entre informação e aconselhamento (#6), com os 3 exemplos de cada lado.

## 3. Arquitetura

```
App web (React) → Backend (FastAPI; não importa nenhuma biblioteca de ML) → Redis (filas: perguntas > documentos > ingestão)
   → Worker (único processo que carrega modelos: leitor e OCR, classificadores, 6 agentes, reranker, verificador NLI,
     LLM local no Ollama) → Postgres + pgvector (índice corpus_juridico, resultados, tarefas)
Apoio: MLflow (registro e versão em uso), S3 local (original só com opt-in), DVC (pipeline), Airflow (rotinas), Evidently (deriva)
```

- **Eventos:** cada evento (status, frase, aviso, concluído) recebe um número de sequência por tarefa, é gravado em `resultados` e publicado no canal da tarefa. Quem reconecta lê o histórico da tarefa (no Redis ou, se expirado, no banco) e recebe o que perdeu (`worker/publicacao.py`).
- **Agentes** (decisão 0002): Triagem (mascara dados e recusa conselho), Pesquisa (lei, súmulas e o documento da pessoa), Análise (frases com trecho), Comunicação (linguagem simples) e Validação (NLI frase a frase). Um orquestrador coordena os cinco.
- **Versões:** cada resultado grava a versão dos modelos, do prompt e dos índices (RNF03).

## 4. Dados

- **Legislação:** 25 normas, 5.284 artigos, do Planalto, com data de coleta (`corpus/manifesto.yml`). Na demo, a CLT e as leis trabalhistas; o Código Civil e o CPC ficam fora por ruído.
- **Jurisprudência:** 349 súmulas do TST e 203 acórdãos do TRT-10 anonimizados (`corpus/jurisprudencia/recorte_demo.jsonl`).
- **Treino e avaliação:** acórdãos do TRT-10 de 2024 (RepoJus), divididos por hash do processo (70/15/15). O conjunto de teste é congelado por hash e conferido no CI.
- **Documentos da demo:** 4 documentos fictícios (`avaliacao/multimodal/documentos/`), gerados em PDF por `scripts/gerar_pdfs_demo.py`.

**[Davi]** Datasheet (#36) e relatório de dados (#43): origem, licença, anonimização, distribuição por classe, o que o Pandera valida, o que mudou do lote 1 ao 2.

## 5. Modelos (o que tem resposta certa)

Regra de promoção (decisão 0004): baseline primeiro; um modelo treinado só entra se vencer por 2 pontos **sem aumentar o erro grave**. Teste congelado; tabela completa em `treino/relatorios/final.md`.

| Tarefa | Em uso | Métrica | Erro grave | Candidato e motivo de não promover |
|---|---|---|---|---|
| Tipo de documento e fase | Regras do cabeçalho | F1 0,942 | 10 fases trocadas | TF-IDF + LR: F1 0,951, mas 14 fases trocadas |
| Resultado de cada pedido | Regras do dispositivo | F1 0,982 | 1 troca grave | — |
| Segmentador | Regras | — | — | TF-IDF + LR (F1 0,924) é candidato para texto sem títulos |
| Intenção (pedido de conselho) | Regras | F1 1,000 nos 35 casos reais | 0 | TF-IDF: F1 0,555 nos casos reais |
| Campos (número, relator, data) | Regex | acerto 0,985 · 0,966 · 0,820 | inventado 0,7% · 2,1% · 3,5% | — |
| BERTimbau + LoRA (tipo) | Não promovido | F1 0,158 (fumaça) | — | Cortado; vira trabalho futuro (decisão 0015) |

**Leitura:** num domínio em que o tribunal escreve com fórmulas fixas ("julgo procedente em parte", "dou provimento"), regras bem medidas são difíceis de bater com o rótulo prata que temos. Onde não há fórmula (texto sem títulos, foto com ruído), os modelos treinados são os candidatos fortes.

## 6. IA: recuperação, geração e verificação

Quadro completo e origem de cada número: `avaliacao/resultados/metricas_finais_ia.md`.

**Recuperação por tipo de fonte.**
- **Legislação:** busca híbrida (BGE-M3 + texto completo, RRF) com o reranker `bge-reranker-v2-m3`. nDCG@5 de 0,959 no desenvolvimento e 0,956 no teste; Recall@3 de 1,00 (`treino/relatorios/benchmark_rerankers.md`).
- **Jurisprudência:** a súmula esperada fica em MRR@10 de 0,86 e chega ao usuário em 15 de 16 perguntas (gabarito em rascunho, `avaliacao/resultados/recuperacao_jurisprudencia.md`). O MRR de 0,13 da integração antiga vinha de uma base sem súmulas.

**Índice único.** Leis e jurisprudência ficam na tabela `corpus_juridico`, com tipo de fonte, versão e estado (candidata → em uso → histórico). A atualização roda pela fila: a carga entra como candidata, passa por regressão e só fica em uso com a aprovação da Curadoria (decisão 0001, `worker/ingestao/corpus_juridico.py`).

**Verificador.** O NLI mDeBERTa, no limiar 0,55, tem precisão e recall de 0,912 nos 105 pares-ouro, e 6 frases sem sustentação foram liberadas (`treino/relatorios/benchmark_nli.md`). O streaming é por frase: o usuário nunca vê uma frase que o verificador ainda não leu.

**Comparação LLM × RAG** (semana 3):

| Configuração (qwen3:8b) | Recusa correta | Fonte esperada | Erros graves (proxy) | s/pergunta |
|---|---|---|---|---:|
| LLM sozinha | 11/15 | 6/11 | 117 de 117 frases | 13 |
| + RAG | 15/15 | 10/11 | 0 de 34 | 53 |
| + RAG + reranker | 15/15 | 9/11 | 0 de 45 | 71 |
| + RAG + reranker + verificador | 15/15 | 9/11 | 0 de 33 | 103 |

O gemma3:4b foi eliminado por falha operacional: com saída estruturada, gera cerca de 4,4 tokens/s no M4 e estourou o prazo de 300 s com RAG. Os critérios de escolha estão na decisão 0016.

**Próximos passos e provas.** O catálogo de fases (RF05) e os checklists (RF08) são conteúdo fixo, com a fonte literal de cada frase, e não saem da LLM (`corpus/catalogo/`). Passam pelas mesmas regras de saída. **[Laysa]** Aprovação na #27.

**[Felipe, 08/12]** Análise de erros: as 2 fontes esperadas que faltaram no sistema completo e o caso do intervalo da jurisprudência ("almoço" × "repouso e alimentação").

## 7. Multimodalidade

**Leitura da foto:** antes do OCR, a foto passa por uma checagem de nitidez, contraste, inclinação, resolução e corte. Foto ruim é recusada com o motivo e o pedido de uma nova foto.

**Conjunto sintético** (4 documentos × 15 variações, `avaliacao/multimodal/resultados/2026-11-25_leitor_sintetico_v4.md`):
- recusa de foto ruim com precisão e recall de 1,00;
- erro de caracteres (CER) de 0,024 nas fotos boas;
- tipo, resultado e pedidos iguais aos do PDF nativo.

**Risco medido:** 2% de ruído de OCR derruba o resultado por pedido de 0,92 para 0,70 (`treino/relatorios/ruido_ocr.md`). Por isso o portão da semana 5 ficou reprovado até a medição com fotos reais.

**[Davi + Felipe]** CER nas cerca de 20 fotos reais (#88) e a decisão do portão S5 (#35).

## 8. MLOps

Detalhe em `docs/relatorio_mlops.md`. Em resumo:
- **Ambiente:** travado (`uv.lock`).
- **Pipeline:** reproduzível e incremental (DVC, 11 estágios); dados validados com Pandera.
- **Rastreio:** MLflow com commit, hash dos dados e máquina em todo experimento. O registro tem candidato → aprovado → em uso, com rollback, e o worker carrega só a versão em uso.
- **Portões no CI** em todo PR: regressão de modelo e de erro grave, esquemas, contratos, isolamento e testes.
- **Monitoramento:** deriva com o Evidently e fila de aprendizado ativo.
- **Airflow:** 3 DAGs (treino e avaliação, monitoramento, manutenção), testadas no M4 em 03/12.
- **ML Test Score:** de 0,5 na semana 1 para 3,5.

## 9. Segurança, LGPD e uso responsável

- **Dados pessoais:** nomes, CPF, CNPJ e endereços são mascarados antes de qualquer agente. Os logs não guardam texto do documento nem da pergunta.
- **Guarda do documento:**
  - sem opt-in, o original é apagado após a análise;
  - os trechos do documento ficam só para o próprio usuário, com prazo de uma sessão;
  - um teste de isolamento no CI garante que a pergunta de uma pessoa não vê o documento de outra.
- **Guardas de entrada:** recusam pedido de conselho, consulta sobre o caso individual e previsão de resultado, sem chamar a LLM.
- **Guardas de saída:** barram conselho, promessa e número fora do trecho.
- **No app:** os prazos aparecem como regra da lei, nunca como "você tem até", e há um aviso fixo de que o app não substitui advogado, Defensoria ou atermação.

**Contas e direitos da pessoa** (rascunho de 04/12, para o Davi revisar):
- **Contas:** senha com Argon2, sessão que expira e limite de tentativas de login.
- **Consentimento:** a guarda do original é opcional, só com conta; fica cifrada, com prazo, e o consentimento é gravado por tarefa.
- **Isolamento:** a tarefa de uma conta só é lida pela própria conta; os trechos do documento são separados por usuário.
- **Apagar meus dados:** remove conta, sessões, consentimentos, tarefas, resultados, originais guardados e, no Redis, eventos, trechos e itens na fila.
- **Exclusão no fim do prazo:** a limpeza (`worker/manutencao.py`) foi verificada em 04/12 num armazenamento local, em
  buckets de teste: apaga a entrada após 24 h e o original após o prazo. Desde 08/12 ela também limpa o banco: apaga os
  trechos do usuário com prazo vencido e as sessões expiradas, e tira da tarefa a referência ao original apagado
  (verificado no Postgres local). Resultados e tarefas não têm prazo próprio e só saem com "apagar meus dados". O
  agendamento no Airflow não foi verificado.
- **O que falta:** o texto dos termos aceitos no cadastro (versão e data gravadas no servidor) ainda é rascunho, sem revisão jurídica.

**[Laysa]** Revisão dos avisos.

## 10. Avaliação com pessoas (plano)

O teste com 5 a 10 pessoas foi cortado nesta versão (decisão 0015). **[Laysa]** Plano (#37): perfil dos participantes; tarefas (entender o resultado da própria sentença, achar o próximo passo); medidas (compreensão antes e depois, SUS, autonomia percebida); critérios de sucesso; cuidados éticos e de consentimento.

## 11. Limitações e desvios

1. **Rótulos prata:** sem dupla anotação nem kappa. As métricas valem para rótulos revisados por amostra.
2. **Curadoria em curso:** catálogo, glossário, model cards, gabarito de jurisprudência e a primeira versão em uso do índice dependem da aprovação jurídica.
3. **Sentença de primeiro grau:** o classificador foi feito para acórdãos. Sentenças usam as regras do leitor multimodal, que têm menos medição.
4. **Bateria pequena:** 15 perguntas na comparação das configurações; uma diferença de um caso não é significativa.
5. **Latência:** na medição por etapa de 08/12 (`avaliacao/latencia/`), 70,5 s em média por pergunta (mediana 86,8 s; máximo 165,6 s) no M4 ligado na tomada. A geração da LLM é 62% do tempo (cerca de 15 tokens/s), e as perguntas mais lentas são as em que a Validação devolve frases. Desde 08/12 a 2ª rodada reescreve só as frases reprovadas: 12% menos tokens gerados no total (até 38% nessas perguntas), 53 frases verificadas entregues em vez de 38 e uma fonte esperada a mais (10 de 11), sem erro grave. Na bateria a velocidade da LLM cai cerca de 27%: a demo deve rodar na tomada.
6. **Cortes com desvio registrado (decisão 0015):** comparação OCR × VLM; LoRA completo; teste com pessoas; entrevistas; Label Studio em operação.

## 12. Trabalho futuro

- BERTimbau + LoRA no tipo de documento, com rótulo ouro.
- Modelo próprio para sentenças de primeiro grau.
- Uma LLM menor com saída estruturada eficiente, ou Análise e Comunicação numa só chamada: a geração (cerca de 15 tokens/s no M4) é o limite de tempo que sobra; as duas mudanças alteram a resposta e exigem nova avaliação.
- Busca direto no pgvector, sem carregar o índice em memória.
- Teste com pessoas.
- Fotos reais em escala.
- Expandir para além do TRT-10.

## 13. Reflexão do CBL

Cada pessoa escreve a própria, em primeira pessoa: o que esperava aprender, o que aprendeu, a decisão técnica de que mais se orgulha e a que mudaria, e como o grupo lidou com a ausência de dois integrantes.

- **[Felipe]**
- **[Davi]**
- **[Laysa]**
