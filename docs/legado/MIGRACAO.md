# Migração do `lex_clt.ai` (atualizada até o commit `ca77933`, tag `v3.6`, 2026-12-03)

A migração inicial partiu do commit `9c3f43f` e foi atualizada para incorporar integralmente a evolução de `9c3f43f..ca77933` (`v3.6`), preservando a estrutura nativa do `Lexai` (`backend/`, `frontend/`, `contratos/`, `worker/main.py`, `worker/filas.py`, `worker/pipelines.py`, `worker/publicacao.py`, `worker/leitura/`, `worker/modelos/`, `worker/evidencia/verificador.py`, `infra/`).

## Mapa de arquivos

| Origem (`lex_clt.ai`) | Destino (`Lexai`) |
|---|---|
| `src/integracao/recuperacao.py` | `worker/evidencia/recuperador.py` |
| `src/integracao/guardrails.py` | `worker/evidencia/guardas.py` |
| `src/integracao/geracao.py` | `worker/evidencia/explicador.py` |
| `src/integracao/prompt_juridico.py` | `worker/evidencia/prompts.py` + `prompts/explicador/{v1,v3}.md` |
| `src/integracao/{duas_etapas,ferramentas,busca_ferramenta,complementar,context_window,prompt_cache,revisao,sinonimos,stracting,observabilidade,clientes_llm,servico,api}.py` | `worker/evidencia/*.py` |
| `src/integracao/{precedentes_lei_posterior,situacao_precedentes,versao_congelada,versao_congelada_v3_5}.json` | `worker/evidencia/*.json` |
| `src/integracao/web/index.html` | `worker/evidencia/web/index.html` |
| `src/integracao/{avaliacao_recuperacao,juiz,comparacao}.py` | `avaliacao/{recuperacao,juiz,comparacao}.py` |
| `src/multiagentes/*` | `worker/evidencia/multiagentes/*` |
| `src/precedentes/*` | `worker/ingestao/precedentes/*` |
| `src/storage/*` | `worker/evidencia/indices/*` |
| `src/jurisprudencia/*` | `worker/ingestao/jurisprudencia/*` |
| `scripts/servir_lexia.py` | `scripts/servir_lexia.py` |
| `scripts/*` (dados, jurisprudência, EC 141, precedentes) | `worker/ingestao/scripts/*` |
| `scripts/*` (geração, juiz, avaliação, multiagentes, Kaggle) | `avaliacao/scripts/*` (e `avaliacao/scripts/kaggle/*`) |
| `notebooks/*` (01 a 05) | `avaliacao/notebooks/*` |
| `data/atualizacoes_legislacao/*` e `reports/legislacao/atualizacoes/*.json` | `corpus/atualizacoes_legislacao/*` |
| `data/evaluation/*` | `avaliacao/dados/*` |
| `data/processed`, `data/chunks` | `dados/processed`, `dados/chunks` (DVC) |
| `reports/legislacao` | `dados/relatorios/legislacao` (DVC) |
| `reports/{integracao,precedentes,jurisprudencia}` | `dados/relatorios/{integracao,precedentes,jurisprudencia}` (Git) |
| `tests/test_*.py` | `tests/legado/test_*.py` |
| `compose.pgvector.yaml` | `infra/docker-compose.yml` |
| `docs/*` | `docs/legado/*` |

## Reescritas e notas da versão congelada (`v3.5` e `v3.6`)

- Imports `src.*` → `worker.evidencia.*`, `worker.evidencia.indices.*`, `worker.evidencia.multiagentes.*`, `worker.ingestao.precedentes.*`, `worker.ingestao.jurisprudencia.*`, `avaliacao.*`.
- Caminhos `data/evaluation/` → `avaliacao/dados/`, `data/` → `dados/`, `reports/` → `dados/relatorios/`, `output/` → `dados/output/`, `data/atualizacoes_legislacao/` → `corpus/atualizacoes_legislacao/`.
- **Hashes da versão congelada (`worker/evidencia/versao_congelada.json` e `versao_congelada_v3_5.json`):** todos os parâmetros e hashes comportamentais (`prompt_sistema_v3`, `escolha_sistema`, `regra_26_e_exemplos`, `escolha_sistema_v3_6`, `tarefa_escolha_v3_6`, `ferramenta`, catálogos JSON e configuração de busca) são **idênticos** aos de `lex_clt.ai@ca77933`. Apenas os 4 hashes de código-fonte abaixo foram atualizados após a reescrita de imports relativos:
  - `codigo_duas_etapas`: `676479c84417a9e1a3d0df0287518f09d81a847fc4d7be32820cb6da4028496a` (origem)
  - `codigo_prompt_juridico`: `aa234f26b4fb839d7df741a33f1f60f924f500e63268c65bf6cd5642f496f4a8` (origem)
  - `codigo_ferramentas`: `21ef8d6e1058fb9d678b9f689598b4475516d0c0ee2c144a06401f2b3a303065` (origem)
  - `codigo_busca_ferramenta`: `8098229747d3d4a31e126e45e6ae368954c772e2c44d2a19d801728e45815293` (origem)
- `backend/` permanece 100% livre de bibliotecas de ML (`tests/backend/test_sem_ml.py`), mantendo o serviço web standalone v3.6 em `worker/evidencia/api.py` + `scripts/servir_lexia.py`.

Atenção:
- Os manifestos de proveniência antigos registram hashes de código; como os imports mudaram, os hashes dos arquivos migrados não batem mais com os manifestos. Reexecutar a etapa gera manifestos novos.
- `data/raw/` (LawCodex e base de jurisprudência) não estava no Git do lex_clt.ai; recriar conforme `corpus/README_lawcodex.md` e `docs/legado/execucao_reproducao.md`.
- Os notebooks citam caminhos antigos nas saídas já gravadas; o código das células foi reescrito.

## Complemento (24/11/2026)

`notebooks/07_integracao_rag_legislacao.ipynb` não veio na migração e foi trazido do GitHub do lex_clt.ai
(branch `semana2/docs-e-geracao`, commit `8a14d2c`) para `avaliacao/notebooks/01_legislacao/`, com as mesmas
reescritas acima (`src.storage.*` → `worker.evidencia.indices.*`, `data/` → `dados/`, `reports/` → `dados/relatorios/`).
É o notebook que `docs/legado/semana2_base_conhecimento_e_rag.md` cita na seção 10 (consulta ao sistema e resposta
com fontes). As saídas gravadas continuam com os caminhos antigos. Para rodar, ele precisa do banco pgvector com os
índices A e D (`.env.pgvector.local`, ver `docs/legado/pgvector.md`) e do Ollama. O restante do GitHub do lex_clt.ai
(notebooks 01–06, `docs/semana2_…`, `requisitos.md`) já estava no Lexai. O `README.md` e o `data/README.md` de lá
descrevem a estrutura antiga; a fonte do LawCodex está em `corpus/manifesto.yml` e `corpus/README_lawcodex.md`.
