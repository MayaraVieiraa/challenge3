# LexAI — Resumo do que já foi feito e unificado

Este documento resume a unificação do projeto **`lex_clt.ai` (`v3.6`, commit `ca77933`)** dentro do repositório oficial **`Lexai`**, além da implementação dos blocos de engenharia, MLOps, produto e setup local previstos em [`docs/manual.md`](manual.md).

> O repositório original `lex_clt.ai` foi preservado intacto (`working tree clean`) como backup/referência.

---

## Visão geral rápida

- **Unificação concluída**: toda a base jurídica, o motor `v3.6` congelado, os pipelines de precedentes/jurisprudência, multiagentes, notebooks, relatórios e testes do `lex_clt.ai` foram migrados para o `Lexai`.
- **5 blocos de produto e MLOps implementados**: índice único no Postgres (Decisão 0001), motor `v3.6` ligado ao app com verificador NLI e streaming por frase validada, esteira TRT-10/Label Studio/BERTimbau/MLflow/Evidently, autenticação + LGPD + MinIO + OCR + RF05/RF08 + frontend completo, e scripts das pendências da `v3.6`.
- **Ambiente local preparado**: `uv`, `.venv`, `.env`, build do frontend e modelos locais (Ollama + Hugging Face + `tiktoken`) já configurados; falta apenas subir os contêineres com o Docker Desktop aberto.

---

## 1. Unificação do `lex_clt.ai` (`v3.6`) no `Lexai`

Seguindo o mapeamento de [`docs/legado/MIGRACAO.md`](legado/MIGRACAO.md):

- **Três bases jurídicas integradas** (com atualizações da EC 141/2026 e divisor da LC 150 em `corpus/atualizacoes_legislacao/`):
  - **Legislação**: 26 normas consolidadas.
  - **Jurisprudência**: 20.000 documentos / ~303.000 chunks (`worker/ingestao/jurisprudencia/`).
  - **Precedentes do TST**: 1.493 precedentes (463 súmulas, 709 OJs e 321 temas de IRR; 1.022 buscáveis e 1.268 chunks) em `worker/ingestao/precedentes/`.
- **Motor `v3.6` congelado (`worker/evidencia/`)**:
  - `recuperador.py`, `guardas.py`, `explicador.py`, `prompts.py`, `prompts/explicador/v3.md`, `duas_etapas.py`, `ferramentas.py`, `busca_ferramenta.py`, `complementar.py`, `context_window.py`, `observabilidade.py`, `prompt_cache.py`, `revisao.py`, `sinonimos.py`, `stracting.py`, `clientes_llm.py`, `servico.py`, `api.py` + `web/index.html`.
  - Catálogos `situacao_precedentes.json` e `precedentes_lei_posterior.json`.
  - **Integridade preservada**: os hashes comportamentais de `versao_congelada.json` e `versao_congelada_v3_5.json` (`prompt_sistema_v3`, `escolha_sistema`, `regra_26_e_exemplos`, `ferramenta`, catálogos JSON e configuração de busca) continuam 100% idênticos; apenas os hashes de código (`codigo_*`) foram atualizados pelos imports relativos novos (com registro dos originais em `docs/legado/MIGRACAO.md`).
- **Multiagentes, avaliação, notebooks e legado**:
  - Multiagentes LangGraph (`Analista` + `Validador`) e buscador SQLite em `worker/evidencia/multiagentes/` (`buscador_local.py`).
  - Juiz, comparação e recuperação em `avaliacao/{juiz,comparacao,recuperacao}.py`.
  - Notebooks `01_legislacao` a `05_docs_precedentes` em `avaliacao/notebooks/` (com saídas preservadas), relatórios em `dados/relatorios/{integracao,precedentes,jurisprudencia}/`, documentação histórica em `docs/legado/` e suíte legada em `tests/legado/`.

---

## 2. Os 5 blocos implementados no `Lexai`

### Bloco 1 — Índice único no Postgres (Decisão 0001)
- **Migração `infra/migracoes/versions/0002_corpus_juridico_unificado.py`**: adiciona `unidade_id`, `texto_entrega`, `metadata`, suporte a `tema_repetitivo` em `tipo_fonte` e índices necessários em `corpus_juridico`.
- **Novo recuperador unificado (`worker/evidencia/corpus_unico.py`)**:
  - `RecuperadorCorpusUnico` consulta `corpus_juridico` filtrando `estado='em_uso'` e `vigencia_fim`, combina busca lexical nativa do Postgres (`tsv` com `websearch_to_tsquery` + `ts_rank_cd`), busca vetorial, RRF e reranker, e converte para `contratos.Evidencia`.
  - `indexar_trechos_usuario` e `buscar_trechos_usuario` isolam trechos do documento enviado estritamente por `conta_id`.
- **Compatibilidade no `recuperador.py`**: modo configurável `auto` | `corpus_unico` | `legado` sem alterar a `Configuracao` congelada.
- **Script de migração e carga (`worker/ingestao/scripts/migrar_para_corpus_juridico.py`)**: migra dos 3 schemas legados (`lex_clt`, `lex_jurisprudencia`, `lex_precedentes`) e também importa diretamente os **5.284 embeddings BGE-M3** já pré-computados no SQLite local do `lex_clt.ai` (`--sqlite-local` + `--artigos-json`).

### Bloco 2 — Motor `v3.6` conectado ao app + Verificador NLI + Streaming por frase validada
- **Verificador NLI (`worker/evidencia/verificador.py`)**:
  - `VerificadorNLI` com `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7`.
  - Regras determinísticas contra **erros graves**: inversão `procedente`/`improcedente` e `deferido`/`indeferido`, porcentagens conflitantes com o trecho-fonte e filtro anti-aconselhamento imperativo (`contem_aconselhamento`).
- **Pipeline com streaming validado (`worker/evidencia/pipeline.py`)**:
  - Segmenta a resposta em frases preservando abreviações jurídicas (`dividir_em_frases`).
  - Só emite cada `contratos.Frase` depois de passar por guarda v3, NLI e guarda de saída.
- **Publicação e Worker (`worker/publicacao.py` e `worker/pipelines.py`)**:
  - `gravador_postgres` faz gravação idempotente em `resultados`.
  - `processar_documento`, `responder_pergunta` e `ingerir_lote` conectados ao fluxo real, garantindo remoção de arquivo temporário quando o usuário não escolhe guardar (`not guardar`).

### Bloco 3 — ML supervisionado, Dados (TRT-10) e MLOps (Semanas 1–3)
- **Anonimização e split sem vazamento (`worker/leitura/anonimizador.py`, `worker/ingestao/scripts/preparar_acervo_trt10.py`)**:
  - Mascara CPF, CNPJ, RG, OAB, e-mail, telefone, CEP, dados bancários/PIX, nomes após marcadores processuais e CID/saúde; faz divisão estratificada por número de processo (`dividir_por_processo`) + validação anti-vazamento.
- **Anotação no Label Studio**:
  - Serviço adicionado no `infra/docker-compose.yml` (`profiles: ["anotacao"]`, porta `18080`).
  - Templates XML (`infra/label-studio/{config_documentos.xml,config_pares_nli.xml}`) e exportador (`worker/ingestao/scripts/exportar_label_studio.py`) com ≥20% de dupla anotação e cálculo de **Kappa de Cohen**.
- **Pares-ouro NLI e benchmark**:
  - Schema (`avaliacao/pares_ouro/schema_nli.json`), 18 pares semente em `avaliacao/pares_ouro/nli_seed_curadoria.jsonl` (marcados como `rascunho_aguardando_curadoria`) e `avaliacao/benchmark_verificador.py`.
- **Treino, Registro e Monitoramento**:
  - Scripts de treino em `treino/{comum.py,baseline_tfidf.py,bertimbau_lora.py,extrator_campos.py}`.
  - Registro/carregamento no MLflow com alias `em-uso` em `worker/modelos/{registro.py,inferencia.py}`.
  - Monitoramento de deriva com Evidently (fallback PSI) e fila de aprendizado ativo em `avaliacao/monitoramento_deriva.py`.

### Bloco 4 — Produto, LGPD, Catálogos RF05/RF08, OCR e Frontend
- **Backend (`backend/`)** — mantendo 100% livre de imports de ML (`test_sem_ml.py`):
  - Autenticação OAuth2/Bearer + Argon2 e rate limit de login (`auth.py`).
  - Guarda cifrada opt-in no MinIO (`armazenamento.py`).
  - Isolamento por `conta_id` (função única `ler_trechos_usuario` em `banco.py`) e rota real `DELETE /conta/meus-dados` para exclusão LGPD completa.
  - Reconexão SSE retomável via `ultimo_ordem`, rotas `/catalogo/fases` e `/catalogo/checklists`, e logs JSON sem PII (`logs.py`, `main.py`).
- **Catálogos e Leitura/OCR**:
  - Rascunhos `corpus/catalogo_fases.yml` (RF05, inclui alerta da Súmula 425 do TST) e `corpus/checklists_provas.yml` (RF08), marcados como `rascunho_aguardando_curadoria`, além de glossário em `worker/evidencia/catalogos.py`.
  - Leitor de PDF com remoção de cabeçalho/rodapé e deshifenização (`worker/leitura/leitor.py`) + fallback de OCR com checagem de qualidade de foto e `PaddleOCR` (`worker/leitura/ocr.py`).
- **Frontend e Teste com Usuários**:
  - Interface completa em `frontend/src/{App.tsx,estilo.css}`: login/cadastro, botão "Apagar meus dados", abas de documento (PDF/câmera + opt-in) e pergunta, citações literais lado a lado, SSE com reconexão automática, painéis RF05/RF08 e acessibilidade (teclado/ARIA).
  - Protocolo de usabilidade (SUS e compreensão) em `avaliacao/teste_usuarios/protocolo_sus_e_compreensao.md`.

### Bloco 5 — Pendências da própria `v3.6`
- Scripts atualizados para suportar `v3.6` (`geracao_v3_6_insistencia` / `--versao v3.6`):
  - `avaliacao/scripts/preparar_fallback_kaggle.py`
  - `avaliacao/scripts/preparar_juiz_kaggle.py`
  - `avaliacao/scripts/montar_revisao_advogado_v3_5.py`
- Exportador para Curadoria criado em `avaliacao/scripts/exportar_quarentena_curadoria.py`: gera CSV e HTML com os **22 precedentes em quarentena** (`cancelamento_noticiado`) e os alertas de `precedentes_lei_posterior.json`.

---

## 3. Ambiente local e verificações já concluídas

### O que já está instalado e em cache nesta máquina
- **Python / `uv`**: ambiente sincronizado em `Lexai/.venv` com 211 pacotes (`dev`, `backend`, `worker`, `legado`).
- **Configuração**: arquivo `Lexai/.env` local gerado (não versionado/gitignored).
- **Frontend**: `npm install` e `npm run build` executados com sucesso (`frontend/dist/` gerado).
- **Modelos locais**:
  - **Ollama**: `qwen3:8b-q8_0` (8,9 GB) e `gemma3:12b` (8,2 GB).
  - **Hugging Face (cache local)**: `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`, `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7`.
  - **Tiktoken**: encoding `cl100k_base` em cache.

### O que já foi testado e passou
- `uv run ruff check .` → **0 erros** (`All checks passed!`).
- `uv run pytest -q tests/backend tests/contratos tests/worker tests/legado/test_integracao_versao_congelada.py` → **34 passed, 40 subtests passed** (incluindo verificação de `backend/` sem ML, contratos, NLI seed, quarentena e hashes da versão congelada).
- `npm run build` em `frontend/` → **verde** (`tsc -b && vite build`).

---

## 4. O que falta fazer (próximos passos)

### Imediato (assim que o Docker Desktop estiver aberto)
No diretório `Lexai`:
1. Subir Postgres (`pgvector`), Redis e MinIO:
   ```zsh
   make up
   ```
2. Rodar as migrações do banco (`0001` + `0002`):
   ```zsh
   uv run alembic upgrade head
   ```
3. Importar os **5.284 embeddings BGE-M3** da legislação para `corpus_juridico` e promover para `em_uso`:
   ```zsh
   uv run --group worker python worker/ingestao/scripts/migrar_para_corpus_juridico.py \
     --sqlite-local "../lex_clt.ai/dados/output/buscador_local/61f4b33423a9389dc78b60c27ebb17fcd91b8c8050a3d537165d9ff36ef9671c.sqlite3" \
     --artigos-json "../lex_clt.ai/data/processed/legislacao/legislacao_artigos_completos.json" \
     --promover
   ```
   *(Se houver dump completo dos schemas `lex_jurisprudencia` e `lex_precedentes`, também dá para rodar o mesmo script direto apontando para o Postgres.)*
4. Subir os 3 processos locais (`backend`, `worker` e `frontend`) para testar ponta a ponta no navegador.

### Médio prazo (depende de dados reais / GPU / Curadoria jurídica)
- **Curadoria (Laisa)**: validar os 22 precedentes em quarentena, aprovar os catálogos RF05/RF08 (`em_uso`) e revisar os pares-ouro NLI.
- **Acervo TRT-10 + Anotação**: ingerir decisões reais do TRT-10 no script anonimizador, anotar no Label Studio (dupla anotação) e treinar/registrar os modelos no MLflow (`BERTimbau + LoRA`, extrator de campos, NLI ajustado).
- **Rodada final `v3.6` (GPU/Kaggle)**: executar segunda passada/fallback, juiz 27B e revisão do advogado na `v3.6`.
- **Semana 7**: testes com usuários reais usando o protocolo SUS e verificação final dos portões no MLflow.
