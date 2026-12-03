# Contexto para continuar o MLOps em qualquer máquina

Escrito em 03/12/2026 no fim da sessão do M4. Leia isto primeiro e depois o desenho: `docs/superpowers/specs/2026-12-03-mlops-design.md`.

## Prompt para abrir a sessão na máquina pessoal

> Sou o Felipe (@femathrl0), responsável por ML, IA, MLOps e portões do Lexai (repositório femathrl0/Lexai). Leia `docs/mlops/CONTEXTO.md` e `docs/superpowers/specs/2026-12-03-mlops-design.md`: são o contexto e o desenho aprovado. Esta máquina tem pouca RAM e não roda LLM local. Aqui fazemos código com dublês, testes, CI, DAGs e documentação. O que precisa do qwen3:8b fica para o M4 em 08/12 e 10/12. O próximo passo é escrever o plano de implementação a partir do desenho e começar pela frente que eu indicar. Explique cada processo enquanto constrói: o que é, por que é essencial em MLOps, os riscos e as métricas.

## Pessoas e datas

- **Felipe:** ML, IA, MLOps e portões. Também aprova as promoções no Airflow.
- **Davi (@Withy-S):** software e dados.
- **Laysa (@paiva-l):** cientista de dados e curadoria. Fez o motor v3.6 (repositório `paiva-l/lex_clt.ai`) e só aprova rascunhos prontos.
- **Mayara e João:** ausentes.
- **Datas:**
  - sexta, 04/12: entrega sem apresentação, com ensaio técnico às 14 h e vídeo de plano B;
  - **sexta, 11/12: apresentação e entrega final.**
- **M4 (o Mac do laboratório, 16 GB):** 04/12 das 14 h às 18 h; terça 08/12 e quinta 10/12 das 8 h às 18 h. É a única máquina que roda o qwen3:8b local.
- **Felipe:** meio período (cerca de 4 h por dia).

## Arquitetura em uma tela

```
frontend (Vite/React) → backend FastAPI (sem ML; Argon2; sessões) → Redis/RQ → worker (ML)
worker: leitura (PDF / foto com OCR da Apple Vision) → modelos por regra → agentes → eventos
eventos: Redis pub/sub + Postgres `resultados` (seq por tarefa; o SSE reconecta com ?ultimo_ordem)
dados: Postgres + pgvector (`corpus_juridico`, 2.661 linhas, todas `candidata`), SeaweedFS (S3), MLflow, Ollama
```

**Os dois motores de resposta (o MVP é os dois atrás de uma chave):**

| Motor | Onde está | Estado |
|---|---|---|
| **B, nossos agentes** (Triagem → Pesquisa → Análise → Comunicação → Validação) | `worker/evidencia/agentes/`, chamado por `worker/pipelines.py:responder_pergunta` | Em uso. Os testes de ponta a ponta do app pela API passaram em 03/12 (23/23) |
| **A, v3.6 da Laysa** (busca em 3 fontes + reranker, geração em duas etapas, tool calling, guardas v3, 2ª passada, fallback llama3.1, quarentena de precedentes, hashes congelados) | `worker/evidencia/servico.py`, `recuperador.py`, `corpus_unico.py`, `pipeline.py:167 executar_pergunta_streaming` (encaixe pronto, nunca chamado) | **Não roda hoje.** Os esquemas `lex_*` não existem, o corpus não foi promovido a `em_uso`, falta o `llama3.1:8b` e `complementar.py` lê `lex_*` |

## Inventário de MLOps (03/12)

O inventário completo está no desenho. Os pontos que pesam:
- **Registro de modelos:**
  - existe: `worker/modelos/registro.py`, `treino/promover.py` e `worker/modelos/em_uso.yml`;
  - não existe: modelo treinado servido ao worker; portão exigido no `promover`; entrada no changelog.
- **DVC:** 11 estágios. O `benchmark_rerankers.json` é lido pelo portão, mas não é gerado pelo DVC.
- **Airflow:** 3 DAGs (`orquestracao/dags/`), com testes no CI e no M4. O DAG de treino nunca rodou de ponta a ponta.
- **Medição em produção:** o `ms` dos agentes é descartado, assim como os tokens do Ollama (`agentes/llm.py:32`). As avaliações de RAG/LLM não vão para o MLflow.
- **Já medido:**
  - legislação: nDCG@5 0,956;
  - jurisprudência: MRR@10 0,86;
  - NLI: P/R 0,912 com limiar 0,55;
  - 4 configurações: 0 erro grave com RAG, contra 117 com a LLM sozinha;
  - qwen3:8b no M4: 12,1 tok/s;
  - memória do worker: 14,67 de 16 GB;
  - tempo por agente: Análise 70 s, Comunicação 43 s;
  - ML Test Score: 3,5.
- **Evidência-chave:** o advogado reprovou 25 de 25 respostas, e o juiz de 27B aprovou as 25. Os arquivos estão em `dados/relatorios/integracao/juiz/`: `concordancia_humano_27b.csv` e `diagnostico_especialista_27b.csv`.

## Decisões tomadas em 03/12

| Tema | Decisão |
|---|---|
| MVP | Os dois motores atrás de uma chave. O Airflow avalia os dois, o portão escolhe e a escolha fica registrada |
| Regra do portão | **Veto** por erro grave na regressão de fidelidade ou por recusa errada em armadilha. Depois vence quem tiver mais fonte esperada e mais fidelidade no NLI; a latência só desempata. Se nenhum passar, fica o motor B |
| Gabarito | Reaproveitar a revisão do advogado: as categorias de erro viram checagens automáticas. Pares-ouro: 105 do NLI e 15 da demo. Ninguém anota nada novo |
| Acompanhamento | O MLflow é o centro: rastros, avaliações e registro de `lexai-motor`. Prometheus/Grafana e Langfuse foram descartados |
| Destaque para a banca | Airflow orquestrando o ciclo inteiro |
| Deploy | Hospedagem de verdade, sem pagar nada. Pedir o GitHub Student Pack (ainda não ativo); o plano B é o Oracle Always Free (ARM, 24 GB) |
| LLM hospedada | Por API, com o mesmo `qwen3-8b`. Só vai texto já mascarado pela Triagem (LGPD) |
| Demo de 11/12 | Versão hospedada; o M4 fica de reserva |
| Aprovação humana | O Felipe |
| Apresentação | Poucos minutos de MLOps no deck. A profundidade fica nas evidências e no guia (`docs/mlops/guia/`) |

## O que roda onde

- **Máquina pessoal (pouca RAM):**
  - `uv sync` sem o grupo `worker`, para não puxar torch;
  - `uv run pytest`, `uv run ruff check`, `make checar-dags`, os DAGs com dublês e a documentação;
  - o MLflow local em SQLite (o fallback de `treino/comum.py:62`).
- **M4:** tudo que carrega torch, Ollama ou o Vision, as rodadas de avaliação com LLM e os DAGs de verdade. Lembretes:
  - **sempre parar o worker** antes de subir o Airflow e o MLflow junto com o Ollama;
  - o `.env` usa `LLM_MODELO=qwen3:8b`;
  - o Node está em `~/.local/node`;
  - o Vite escuta em `localhost`.
- **Servidor (quando existir):** Docker Compose de produção, com a LLM por API.

## Problemas em aberto relevantes

- **#124**, sobre fidelidade nas perguntas sobre o documento:
  - uma ementa de outro processo foi escrita como se fosse a sentença da pessoa;
  - um dispositivo longo foi removido pelo NLI.

  Os dois entram no conjunto de regressão de fidelidade.
- **Dois catálogos:**
  - `corpus/catalogo_fases.yml` (do Davi, sem fonte) é servido pelo backend;
  - `corpus/catalogo/` (com fonte) é usado pelo worker.

  Falta unificar.
- **Para depois:**
  - #46: rodada final em 08/12;
  - #15: revisão humana;
  - #39: promover depois da Laysa;
  - #94: relatório;
  - #42 e #49: portões;
  - #91: ensaio, vídeo e tag;
  - PRs do Dependabot #114–#117 em aberto;
  - branch local `wip/validacao-dispositivos`, que existe só no M4.

## Próximos passos (ordem do desenho)

1. **F0:** este documento, já feito. Pedir o Student Pack; testar o Oracle Free e o plano gratuito da API da LLM.
2. **Máquina pessoal, de 05 a 07/12:**
   - F2: tokens e rastros no MLflow, sem texto livre;
   - F3: avaliador único, meta-avaliação e backfill dos benchmarks antigos;
   - F4: pyfunc `lexai-motor`, portão exigido no `promover` e rollback;
   - F5: DAGs `lexai_corpus` e `lexai_motor`, com aprovação humana.
3. **M4, 08/12:** F1, com a chave e o v3.6 rodando sobre o corpus unificado. Rodar os DAGs de verdade.
4. **09/12:** F6 (hospedagem) e F7 (decisões 0017–0021 e guia).
5. **M4, 10/12:** rodada final, capturas, slides (F8) e ensaio.
