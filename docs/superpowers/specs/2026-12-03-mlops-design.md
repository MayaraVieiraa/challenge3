# Desenho: MLOps do Lexai, de ponta a ponta, até 11/12

## Contexto e intenção

O Felipe (@femathrl0) cuida de ML, IA, MLOps e dos portões num grupo de 3 pessoas. A Mayara e o João estão ausentes. A entrega final é **sexta, 11/12**.

**O que ele quer:** fechar a parte dele no nível mais alto que o tempo permitir:
- um caminho real de deploy dos modelos;
- engenharia de ML bem feita;
- métricas e observabilidade do RAG, das LLMs e dos agentes;
- benchmarks registrados;
- cada decisão com justificativa profunda e alinhada;
- **Airflow como carro-chefe**.

O MVP é **o trabalho da Laysa (o motor v3.6, a IA integrada) funcionando junto com o nosso sistema**. A tela não precisa ser bonita. Ele também quer **entender cada peça**: por que ela é essencial para MLOps, quais riscos traz e quais métricas importam. Parte do planejamento vai acontecer na máquina pessoal dele, então o contexto completo precisa estar escrito no repositório.

### O que existe hoje (inventário de 03/12)

- **Registro e promoção existem, mas nenhum modelo treinado chega ao worker.** O worker usa regras e modelos do Hugging Face fixados em `worker/modelos/em_uso.yml`.
  - `treino/promover.py` não exige o portão.
  - `docs/changelog_modelos.md` registra "nenhuma versão promovida".
- **Airflow tem 3 DAGs:**
  - `lexai_treino_avaliacao`: 11 estágios do DVC em fila;
  - `lexai_monitoramento`: desvio e aprendizado ativo;
  - `lexai_manutencao`.

  Faltam DAGs de corpus, de avaliação de RAG/LLM e de promoção do motor. O de treino nunca rodou de ponta a ponta.
- **Em produção, quase nada é medido.**
  - O `ms` de cada agente é descartado (`worker/pipelines.py:181-184`).
  - `worker/evidencia/agentes/llm.py:32-38` descarta tokens e durações do Ollama.
  - Não existe métrica de acionamento de guardas.
  - Nenhuma avaliação de RAG/LLM vai para o MLflow. Só três rotinas de `treino/` registram: benchmark de reranker, benchmark de NLI e memória/latência.
- **O motor v3.6 da Laysa não roda hoje.**
  - Os esquemas `lex_*` não existem no banco.
  - `corpus_juridico` tem 2.661 linhas, todas `candidata`.
  - Falta o `llama3.1:8b`, que é o fallback.
  - O `.env.pgvector.local` do `scripts/servir_lexia.py` não existe.
  - O modo corpus único (`worker/evidencia/corpus_unico.py`) lê `corpus_juridico` com `estado='em_uso'`.
  - Ainda presos a `lex_*`: `complementar.py` (2ª passada) e, provavelmente, `busca_ferramenta.py`.
  - O ponto de encaixe está pronto e nunca foi usado: `worker/evidencia/pipeline.py:167 executar_pergunta_streaming`.
- **Evidência mais forte do projeto:** na revisão do advogado (`dados/relatorios/integracao/juiz/`), **25 de 25 respostas foram reprovadas, e o juiz LLM de 27B aprovou as 25** (concordância 0%). O validador por regras concordou com o advogado em 10 de 25. **Conclusão:** juiz LLM sem calibração não serve como portão.
- **Números já medidos que vamos reaproveitar:**
  - legislação nDCG@5 0,956;
  - jurisprudência MRR@10 0,86;
  - NLI P/R 0,912 com limiar 0,55;
  - 4 configurações (n=15): 0 erros graves com RAG, contra 117 com a LLM sozinha;
  - M4: qwen3:8b gera 12,1 tok/s, o worker ocupa 14,67 GB de 16 GB, sobram 1,33 GB;
  - bateria de agentes: Análise 70 s e Comunicação 43 s por pergunta;
  - ML Test Score 3,5.

## Decisões do Felipe (03/12)

| Tema | Decisão |
|---|---|
| MVP | **Os dois motores atrás de uma chave.** O Airflow avalia os dois no mesmo conjunto, o portão compara, e o motor em uso é escolhido com justificativa registrada (campeão/desafiante) |
| Gabarito do portão | **Reusar a revisão do advogado** (25 respostas) e os pares-ouro existentes (105 do NLI, 15 perguntas da demo). Ninguém faz anotação nova |
| Deploy | **Hospedar de verdade**, sem pagar nada: crédito do GitHub Student Pack, que ainda **não está ativo** |
| LLM hospedada | **API com o mesmo modelo** (`qwen3-8b` via OpenRouter ou equivalente); justificativa de LGPD registrada |
| Demo de 11/12 | **Versão hospedada, com o M4 de reserva** |
| Destaque para os mentores | **Airflow orquestrando o ciclo inteiro** |
| Acompanhamento | **Abordagem A: MLflow como centro** |
| Aprovação humana no Airflow | **O Felipe aprova**, e a avaliação registrada serve de justificativa |
| Regra do portão entre motores | **Veto** com qualquer erro grave na regressão de fidelidade ou recusa errada em armadilha. Entre os que passam, vence quem tiver **mais fonte esperada e mais fidelidade NLI**; a latência só desempata. **Se nenhum passa, fica o atual (agentes)** e o desvio é registrado. Primeira linha de base: o motor B como está em 08/12 |
| Uso das 25 reprovações do advogado | **Virar checagens automáticas:** as categorias de erro de `diagnostico_especialista_27b.csv` (citação, memória, escopo...) viram regras reproduzíveis no CI e no Airflow, aplicadas às respostas novas dos dois motores |
| Apresentação | Poucos minutos de MLOps no deck do grupo: a profundidade vai para as evidências escritas |
| Aprendizado | **Guia escrito por parte** e **explicação no chat durante a construção** |
| Tempo | **Meio período (~4 h/dia).** M4 em 04/12 (14–18 h), 08/12 e 10/12 (8–18 h). A máquina pessoal tem pouca RAM: serve para planejar, testes leves, CI e Airflow leve |

## Metas, não-metas, anti-metas

**Metas**
1. **Um ciclo de vida que roda de verdade no Airflow, com histórico:**
   - corpus: ingestão → índice candidato → regressão → aprovação → promoção;
   - motor: avaliação dos dois → portão → aprovação → promoção → rollback;
   - monitoramento: métricas de produção → desvio → alerta.
2. **Os dois motores servindo atrás da chave**, com o MLflow registrando qual está em uso, em que versão e com que evidência.
3. **Observabilidade de cada resposta:** tempo por agente ou etapa, tokens, tentativas, guardas acionadas, fidelidade (NLI) e fontes. Tudo no MLflow Tracing, sem texto pessoal.
4. **Benchmarks e avaliações como execuções comparáveis no MLflow**, com conjunto, versão do motor, prompt (hash), modelo e métricas.
5. **Decisões com justificativa:** um registro de decisão para cada escolha grande, com o número que a sustenta.
6. **Versão hospedada no ar** com deploy por workflow, health check e rollback.
7. **Guia de estudo por parte e documento de passagem de contexto** no repositório.

**Não-metas**
- Interface bonita.
- Kubernetes.
- Prometheus/Grafana e Langfuse (abordagens B e C, descartadas).
- Retreinar o LoRA.
- Anotação nova de gabarito.
- GPU própria.

**Anti-metas** (falharia mesmo funcionando)
- Um portão que aprova por juiz LLM sem calibração, contradizendo a evidência do advogado.
- Promover um motor ou corpus sem a evidência registrada.
- Dado pessoal (pergunta, documento ou resposta crua) em rastro, MLflow, log ou API externa sem máscara.
- Airflow "de enfeite": DAGs que só carregam e nunca rodaram.
- Quebrar a demo do M4 (plano B) ou o roteiro já testado.

## Restrições

- **Memória:** no M4, o worker com a LLM local ocupa cerca de 14,7 GB de 16 GB. Airflow, MLflow e o worker não cabem juntos com o Ollama. No servidor, a LLM vai por API e o worker precisa de cerca de 6 GB (bge-m3, reranker e NLI em CPU).
- **Student Pack pendente:** a verificação pode levar dias.
  - **Caminho principal:** pedir a verificação hoje.
  - **Plano B sem custo:** Oracle Cloud Always Free (ARM A1, 4 OCPU, 24 GB). Pede cartão só para verificação, a confirmar. ARM exige imagens `linux/arm64` no `imagens.yml`.
- **API da LLM sem custo:** usar o plano gratuito do OpenRouter (`qwen/qwen3-8b:free`) ou de outro provedor compatível com OpenAI, com limite de requisições. A confirmar no dia 04/12. Se o limite travar, o caminho é um crédito pequeno ou um provedor com plano gratuito maior, sempre registrando a troca.
- **LGPD:** só sai para a API texto já mascarado pela Triagem. Os documentos enviados ficam no servidor. A decisão é registrada.
- **Tempo:** cerca de 28 a 32 h no total. **Prioridade de corte**, do primeiro a cortar ao último: Evidently em tráfego real → aprendizado ativo → hospedagem do Airflow (cai para mostrar o histórico do M4) → MLflow Tracing completo (cai para métricas por execução). **Nunca cortar:** os DAGs de motor e corpus rodando, o portão com gabarito e a chave dos dois motores.
- **O gabarito do advogado é 100% "reprovado".** Só mede quantas reprovações o avaliador acerta (especificidade), não quantas aprovações. É uma limitação a declarar, e por isso se combina com os pares-ouro balanceados.

## Abordagens consideradas

- **A. MLflow como centro (escolhida).** MLflow 3 para:
  - Tracing de LLM e agentes;
  - avaliações como execuções;
  - Model Registry dos motores, com aliases em-uso/anterior/candidato.

  O Airflow orquestra e o Evidently cobre o desvio. **Ganho:** uma única fonte da verdade, cabe na memória e o MLflow já está no projeto. **Custo:** os gráficos de operação são mais simples.
- **B. MLflow + Prometheus/Grafana.** O painel de operação e os alertas são melhores, mas são 2 serviços a mais, mais memória e mais horas, para um ganho de um slide.
- **C. MLflow + Langfuse.** A tela de LLM é melhor, mas seriam dois sistemas de registro, e o Langfuse precisa de Postgres e ClickHouse próprios.
- **Descartadas sem entrar na comparação:** Kubernetes, por ser exagero para um servidor, e Airflow gerenciado na nuvem, por ser pago.

## Arquitetura alvo

```
                 ┌──────────── Airflow (orquestra, com histórico) ─────────────┐
                 │ lexai_corpus: ingerir → índice candidato → regressão →      │
                 │               [aprovação Felipe] → promover → smoke test    │
                 │ lexai_motor:  avaliar(motor A, motor B) no mesmo conjunto → │
                 │               portão → [aprovação] → alias em-uso → verificar│
                 │               → rollback automático se o smoke test falhar  │
                 │ lexai_treino (existente) · lexai_monitoramento · manutenção │
                 └───────┬──────────────────────────────┬──────────────────────┘
                         ▼                              ▼
   MLflow: execuções de avaliação · Model Registry ("lexai-motor": A/B como versões; corpus) · Tracing
                         ▲                              │ alias em-uso
   worker: chave de motor ──► Motor B (nossos agentes)  │
                          └─► Motor A (v3.6 Laysa, via executar_pergunta_streaming)
           cada resposta → rastro (etapas, ms, tokens, guardas, NLI) → MLflow + resumo numérico
   backend/frontend inalterados (contrato de eventos igual nos dois motores)
```

## Frentes de trabalho

Cada frente gera código, um guia de estudo em `docs/mlops/guia/` e, quando houver escolha grande, um registro em `docs/decisoes/`.

### F0. Passagem de contexto (primeiro, 04/12)

`docs/mlops/CONTEXTO.md` é o documento que o Felipe leva para a máquina pessoal e cola no Claude de lá. Ele traz:
- quem é quem, datas e janelas do M4;
- a arquitetura dos dois motores;
- o inventário acima, com números e caminhos;
- todas as decisões desta sessão;
- os riscos;
- o que roda na máquina pessoal (`uv sync` sem o grupo `worker`, testes, CI, DAGs) e o que precisa do M4;
- um prompt pronto para começar a sessão lá.

Este desenho também vai para `docs/superpowers/specs/2026-12-03-mlops-design.md`.

**Por que é essencial:** reprodutibilidade de contexto. É a mesma ideia de MLOps (não depender da máquina nem da memória de ninguém) aplicada ao próprio trabalho.

### F1. Os dois motores atrás de uma chave (o MVP)

- **Fazer o v3.6 rodar sobre o corpus unificado:**
  - promover `corpus_juridico` para `em_uso` pelo DAG de corpus (que é a F5, então F1 e F5 se encontram aqui);
  - tirar `complementar.py` e `busca_ferramenta.py` de `lex_*` e levá-los para `corpus_juridico`;
  - LLM configurável: Ollama no M4, API no servidor, usando `clientes_llm.py`, que já suporta os dois;
  - fallback `llama3.1:8b` só se couber; senão, registrar o desvio.
- **Chave `LEXAI_MOTOR`** em `worker/pipelines.py:_orquestrador()` / `responder_pergunta`:
  - `agentes` → `montagem.montar` (atual);
  - `v36` → `Servico` + `executar_pergunta_streaming` com o `publicar` do worker.

  O worker resolve a chave pelo alias `em-uso` do modelo `lexai-motor` no MLflow (`worker/modelos/registro.py`, ordem MLflow → fixado). O `.env` serve só como fallback.
- **Teste de contrato:** os dois motores emitem os mesmos eventos (`contratos/eventos.py`). Frontend e backend não mudam.
- **Risco:** o v3.6 tem hashes congelados (`tests/legado/test_integracao_versao_congelada.py`). Qualquer mudança em `duas_etapas`, `ferramentas` ou `busca_ferramenta` quebra o congelamento. **Regra:** adaptar por injeção (passar o recuperador ou a conexão), sem editar as peças congeladas. Se for inevitável, registrar a nova versão `v3.6.1` com novos hashes e um registro de decisão.

### F2. Observabilidade (RAG, LLM, agentes)

- **`llm.py`:** guardar `prompt_eval_count`, `eval_count`, `total_duration` e `eval_duration`, além das tentativas e das falhas de esquema, e subir isso por `Saida.dados`. A mesma coisa vale para `clientes_llm.py` no motor A (API: `usage`).
- **Rastro de cada resposta:**
  - **Motor B:** no fim de `responder_pergunta`, transformar o `estado.para_registro()` (que já vem sem pergunta nem arquivos) num **MLflow Trace**: um span por agente, com `ms`, tokens, ação da triagem, sinais, nº de trechos e notas do reranker, frases geradas, liberadas e removidas, devoluções e p(sustenta).
  - **Motor A:** fazer o mesmo a partir de `etapas[]` de `servico.py:263-276`.
  - **Garantia:** nenhum texto livre. Reaproveitar o filtro de `worker/modelos/monitoramento.py:19` e os campos de `observabilidade.py`.
- **Resumo numérico de cada resposta** na JSONL de `monitoramento.registrar`: motor, versão, latência total, tokens, taxa de liberação, guardas e "sem fonte confiável". Isso alimenta o `deriva.py`. Acrescentar as colunas de validação e de motor em `COLUNAS`.
- **`Versoes`** (`contratos/base.py`) ganha `prompt_sha256`, `motor` e a versão do corpus.
- **`worker/metricas.py` e o `painel`** continuam para a operação (fila, primeira frase e falhas).
- **Guia:** os "três pilares" (métricas, logs e rastros) e por que LLM precisa de rastro, não só de log.

### F3. Avaliação e benchmarks como execuções comparáveis

- **Um avaliador único** (`avaliacao/rodar_avaliacao.py`) que recebe um motor (A ou B) e um conjunto e registra no MLflow (`treino/comum.py:173 registrar_mlflow`, com tags de commit, hash dos dados e máquina). Os conjuntos:
  - **advogado:** as 25 perguntas revisadas, contadas como reprovações que o motor novo ainda repete ou não. Quando houver a razão escrita, ela vira checagem;
  - **perguntas da demo:** as 15, com fonte esperada, armadilhas e erros graves por proxy;
  - **regressão de fidelidade:** os casos do art. 542, do "improcedente" e do aviso prévio (issue #124) e os erros graves já achados;
  - **pares-ouro NLI:** 105.
- **Métricas por execução:**
  - recusa correta;
  - fonte esperada;
  - frases com fonte;
  - erros graves (proxy) e regressões;
  - fidelidade pelo NLI;
  - Flesch;
  - p50 e p95 de latência;
  - tokens por resposta;
  - custo estimado da API.
- **Meta-avaliação** (`avaliacao/meta_avaliacao.py`): concordância de cada avaliador automático (regras, NLI e juiz LLM, a partir do que já existe em `dados/relatorios/integracao/juiz`) com o advogado. Ela justifica a decisão de **o portão usar regras + NLI calibrado e nunca o juiz LLM**, e declara a limitação de ter só reprovações.
- **Portão de fidelidade no CI** (o TODO de `ci.yml:39`): rodar a regressão de fidelidade sem LLM, com respostas gravadas, e as checagens das guardas.
- **Levar os benchmarks antigos para o MLflow** (um script de backfill): `relatorio_semana3`, `metricas_finais_ia` e `integracao/*`. Assim, toda decisão passada vira uma execução clicável.

### F4. Registro e deploy dos modelos

- **`lexai-motor` no MLflow Model Registry como modelo pyfunc**, com a configuração congelada:
  - motor;
  - versão;
  - LLM;
  - prompts e hashes;
  - corpus;
  - limiares;
  - assinatura e exemplo de entrada.

  As versões levam aliases `candidato`, `aprovado`, `em-uso` e `anterior`, e tags com o ID da execução de avaliação.
- **`treino/promover.py` passa a exigir o portão:** lê a execução de avaliação ligada e roda `portao_regressao` contra a linha de base. Sem aprovação, não promove. Ao promover, atualiza `em_uso.yml` e `linha_base.json` sozinho e escreve em `docs/changelog_modelos.md`.
- **Rollback:** `--rollback` já existe. A partir de agora, ele é chamado automaticamente pelo DAG quando o smoke test pós-promoção falha.
- **Remover `worker/modelos/inferencia.py`**, que é código morto.
- **Imagens:** `imagens.yml` com `linux/arm64`, se o servidor for ARM.
- **`deploy.yml`:** `pull` → backup → `up -d` → `/api/ready` → smoke test, com uma pergunta da demo e checagem de que a resposta tem fonte; se falhar, rollback para a tag anterior.

### F5. Airflow (o destaque)

- **`lexai_corpus` (novo):**
  - `worker/ingestao/corpus_juridico.py` já tem `ingerir`, `regressao(:183)` e `promover(:207)`;
  - a sequência é ingestão → índice candidato → regressão de recuperação (nDCG/MRR contra a linha de base) → **aprovação humana** → promover → smoke test.
- **`lexai_motor` (novo):**
  - avalia os dois motores em paralelo (mapeamento dinâmico de tarefas) no mesmo conjunto (F3) → compara → portão → **aprovação humana**, com o resumo das métricas na tela → alias `em-uso` → smoke test → rollback se falhar;
  - roda por gatilho de Asset: quando um corpus novo é promovido ou um prompt muda.
- **`lexai_treino` (existente):** rodar de ponta a ponta pela primeira vez e registrar o modelo `candidato` quando o portão aprovar.
- **`lexai_monitoramento` (existente, ampliado):** junta o resumo numérico das respostas (F2) → Evidently/K-S → alerta → lote de aprendizado ativo. Ganha uma checagem da idade do modelo, que é o item Mo4 do ML Test Score.
- **Aprovação humana:**
  - usar os operadores de human-in-the-loop do Airflow 3.1 (`ApprovalOperator`/`HITLOperator`), a confirmar na 3.1.3;
  - **fallback:** um sensor que espera um parâmetro ou Variable definido pela tela.
- **Operação:**
  - callbacks de falha que escrevem num log e numa issue, opcionalmente;
  - Connections e Variables em vez de variáveis de ambiente;
  - resultados gravados no MLflow e no S3 em vez de ficarem no contêiner;
  - `checar_dags.py` atualizado para 5 DAGs;
  - CI carregando os DAGs.
- **Guia:** o que é um DAG, idempotência, retentativas, Assets, por que orquestrar e não só agendar, e o paralelo com o ciclo CT/CD do Google MLOps nível 1–2.

### F6. Hospedagem

- **Um servidor:**
  - Student Pack (DigitalOcean ou Azure) quando aprovar; Oracle Always Free como plano B;
  - Docker Compose de produção (`infra/docker-compose.prod.yml`) com Caddy (HTTPS), backend, worker, Postgres, Redis, SeaweedFS, MLflow e Airflow;
  - a LLM vai por API, e a chave fica em segredo, nunca no repositório.
- **Dimensionamento:** worker ~6 GB, Airflow ~2 GB, MLflow e Postgres ~1 GB. Precisa de pelo menos 12 GB.
- **Segurança mínima:** Airflow e MLflow atrás do Caddy com autenticação básica, firewall só com 80/443/22 e backup do Postgres antes de cada deploy.

### F7. Decisões e guia de estudo

- **Registros de decisão novos:**
  - 0017: motor em uso escolhido pelo portão, com os números;
  - 0018: MLflow como centro (A contra B e C);
  - 0019: hospedagem e LLM por API (custo e LGPD), fechando a 0012;
  - 0020: juiz LLM não serve como portão (meta-avaliação);
  - 0021: gabarito, limitações e o que faria com mais tempo.
- **Guia em `docs/mlops/guia/`,** um arquivo por parte: ciclo de vida, Airflow, registro e deploy, avaliação e portões, observabilidade, monitoramento e desvio, decisões e riscos. Cada parte responde:
  - o que é;
  - por que é essencial;
  - como funciona aqui (com os arquivos);
  - que métricas olhar e como ler cada uma;
  - riscos;
  - como explicar em 30 s;
  - perguntas difíceis prováveis.
- **Atualizações:**
  - `treino/ml_test_score.md`: antes e depois (meta: subir de 3,5);
  - `docs/relatorio_mlops.md`;
  - `docs/relatorio-final.md`, na seção de MLOps.

### F8. Como mostrar aos mentores (poucos minutos)

1. **Um slide do ciclo de vida** com a captura do grafo real do Airflow (`lexai_motor`), em verde, com data.
2. **Um slide de "decisão medida":** o juiz de 27B aprovou 25 respostas que o advogado reprovou. Por isso o portão usa gabarito humano, regras e NLI calibrado, e o motor em uso foi escolhido assim (números da 0017).
3. **Uma história de 30 s:** o erro do art. 542 apareceu no teste de ponta a ponta → virou caso de regressão → o portão passou a barrar → a correção entrou. É observabilidade pegando um erro de fidelidade.
4. **Ao vivo (30–60 s), na URL hospedada:** a pergunta da demo, e depois o MLflow mostrando o rastro dessa resposta (tempo por agente, tokens e NLI).
5. **Apêndice e um material de uma página** (página publicada) com links para as execuções do MLflow, os DAGs e os registros de decisão, para perguntas depois.
6. **ML Test Score antes e depois** como medida de maturidade.

## Cronograma (meio período)

| Dia | Onde | O quê |
|---|---|---|
| Sex 04/12 manhã | Pessoal | F0 (CONTEXTO.md e este desenho no repositório). Pedir o Student Pack. Tentar o Oracle Free. Testar o plano gratuito da API da LLM |
| Sex 04/12 14–18 h | M4 | Compromisso do grupo (ensaio e vídeo). Se sobrar tempo: medir o v3.6 no corpus unificado (viabilidade da F1) |
| Sáb 05 – Seg 07 | Pessoal | F2 (código e testes com dublês), F3 (avaliador, meta-avaliação, backfill no MLflow), F4 (pyfunc, portão no `promover`, rollback), F5 (DAGs `lexai_corpus` e `lexai_motor` com dublês e CI). F6: subir o servidor quando houver crédito |
| Ter 08/12 8–18 h | M4 | F1 completa (chave, v3.6 no corpus e contrato). Rodar os DAGs de verdade: corpus → motor (os dois motores com qwen3:8b local) → promoção. Primeira execução de ponta a ponta de `lexai_treino` |
| Qua 09/12 | Pessoal/servidor | F6: deploy hospedado, DAGs no servidor com a LLM por API, smoke test e rollback testados. F7: registros de decisão e guia |
| Qui 10/12 8–18 h | M4 | Rodada final (#46), congelamento, capturas, slides da F8 e ensaio. O M4 fica pronto como plano B |
| Sex 11/12 | — | Apresentação |

## Riscos principais

| Risco | Efeito | Mitigação |
|---|---|---|
| Student Pack não aprova a tempo | Sem servidor | Oracle Always Free. Último recurso: o M4 como "produção" e a URL mostrada no M4 |
| v3.6 não roda sobre o corpus unificado | MVP sem o motor A | Medir a viabilidade em 04/12. Se travar, o motor A entra só no conjunto de avaliação (respostas gravadas) e o desvio é registrado |
| Limite da API gratuita | Avaliação longa trava | Avaliação pesada no M4 com o Ollama; a API fica só para o servidor e o smoke test. Cache de respostas por hash |
| Hashes congelados do v3.6 | Teste legado quebra | Injeção sem editar peças congeladas, ou v3.6.1 com registro de decisão |
| Memória no M4 | Airflow, MLflow e worker com o Ollama não cabem juntos | Rodar os DAGs com o worker parado, um passo por vez (o Airflow chama a avaliação como processo) |
| Gabarito só de reprovações | Portão enviesado | Combinar com os pares-ouro balanceados e declarar a limitação na 0020/0021 |
| Dado pessoal em rastro ou API | LGPD | Filtro de campos reaproveitado, testes que falham com texto livre e máscara antes da API |
| Tempo (~30 h) | Não fechar tudo | Ordem de corte definida em Restrições; o essencial (DAGs de corpus e motor, portão, chave) primeiro |

## Decisões minhas (revisão do desenho), para o Felipe conferir

1. **Motor A com API:** a pergunta passa pela máscara da Triagem **antes** de entrar no motor. Isso é injeção, sem editar as peças congeladas, e preserva os hashes.
2. **Cada backend de LLM é uma versão separada de `lexai-motor`**: Ollama local no M4 e API no servidor. A versão da API só recebe o alias no servidor depois de passar numa avaliação curta (as 15 perguntas da demo mais a regressão de fidelidade), com cache por hash para caber no limite gratuito.
3. **Linha de base do corpus:** medida de novo sobre `corpus_juridico` (nDCG/MRR) antes da primeira promoção, já que os números antigos podem ter vindo de `lex_*`. A promoção entra como um lote único e versionado. Antes de promover, confirmo que a demo do M4 continua funcionando.
4. **Dados do servidor:** recebem um dump do Postgres do M4, com os embeddings prontos, sem reingestão em CPU. O MLflow do servidor começa do zero e recebe as execuções principais pelo script de backfill (F3).
5. **Monitoramento com pouco tráfego:** mede o tráfego da avaliação, da demo e do smoke test, e declara essa limitação. Por isso o "Evidently em tráfego real" já é o primeiro corte.

## Fica para o construtor

- Nomes exatos de arquivos e funções novas, e a forma do pyfunc.
- Formato exato do span ou atributo do MLflow Tracing.
- Escolha do provedor gratuito da API (OpenRouter ou equivalente), desde que seja o mesmo modelo.
- Layout dos slides.

## Verificação

- **CI verde:**
  - DAGs carregam (5);
  - testes de contrato dos dois motores;
  - teste "sem texto livre" nos rastros;
  - portão de fidelidade com respostas gravadas;
  - `promover` recusa sem a execução aprovada;
  - `tests/legado/test_integracao_versao_congelada.py`.
- **No M4 em 08/12:**
  - o histórico do Airflow mostra `lexai_corpus` e `lexai_motor` verdes de ponta a ponta;
  - o MLflow tem as execuções dos dois motores, a meta-avaliação e o alias `em-uso` apontando para o escolhido;
  - `docs/changelog_modelos.md` tem a primeira linha real;
  - o teste de ponta a ponta da API (o do PR #122) passa com `LEXAI_MOTOR` em cada valor.
- **Rollback de verdade:** forçar o smoke test a falhar e ver o alias voltar para `anterior`.
- **Hospedado:**
  - a URL pública responde a uma pergunta da demo com fonte;
  - o rastro da resposta aparece no MLflow;
  - o `deploy.yml` faz rollback quando o `/api/ready` falha.
- **Documentação:** `docs/mlops/CONTEXTO.md` permite abrir uma sessão nova na máquina pessoal sem esta conversa. Teste: ler só ele e responder "o que falta e onde".
