# Guia de execução e validação: Challenge 3

Escrito em 08/12/2026, seguindo os passos num MacBook M4 de 24 GB. Os comandos abaixo foram executados nessa data, nesta
ordem, e o resultado de cada um está na coluna "Aprovado quando". Para o serviço legado no Windows (dump do banco
pgvector), veja `docs/instalacao_local.md`.

**Execução histórica × reproduzida.** Os números das rodadas de 17/11 a 03/12 (Kaggle e M4) estão nos relatórios de
cada pasta. O que foi reproduzido no Challenge 3 está marcado como "reproduzido em 08/12".

## 1. Pré-requisitos

| Item | Versão usada | Observação |
|---|---|---|
| macOS no Apple Silicon | M4, 24 GB | o worker usa a GPU (`mps`); com 16 GB a folga é pequena (`treino/relatorios/memoria_latencia_m4.md`) |
| Docker Desktop | 29.6 | aberto antes do `make up` |
| Ollama | com `qwen3:8b` | `ollama pull qwen3:8b` (5,2 GB) |
| uv | 0.13 | `curl -LsSf https://astral.sh/uv/install.sh \| sh` (instala em `~/.local/bin`, sem permissão de administrador) |
| **Python 3.12** | 3.12 | **não use 3.14**: o `paddlepaddle` (OCR) só tem pacotes até 3.13, e sem ele a coleta dos testes falha. O CI também usa 3.12 |
| Node | 22 ou mais novo | para o frontend |

## 2. Preparar o ambiente

```bash
cp .env.example .env          # preencha as senhas; segredos nunca entram no Git
uv venv --python 3.12         # o uv baixa o Python 3.12 se faltar
uv sync --frozen --group dev --group backend --group legado --group worker --group treino --group ocr --group multiagentes
make up                       # Postgres, Redis, MLflow e MinIO
make migrar
```

| Etapa | Aprovado quando | Reprovado / o que fazer |
|---|---|---|
| `uv sync` | termina sem erro | erro de `paddlepaddle` sem pacote para `cp314`: o `.venv` está em 3.14; refaça com `uv venv --python 3.12 --clear` |
| `make up` | 4 contêineres `Running` | Docker fechado: abra o Docker Desktop |
| `make migrar` | `alembic upgrade head` sem erro | banco fora do ar: confira `make up` e a porta do `.env` |

## 3. Testes automáticos

```bash
make test                     # unidade, sem serviços externos
make portao-regressao         # nenhum modelo piorou em métrica principal nem em erro grave
make test-integracao          # com o make up no ar
cd frontend && npm install && npm test && npm run build
```

| Etapa | Aprovado quando (reproduzido em 08/12) |
|---|---|
| `make test` | 1.082 passaram, 6 pulados, com todos os PRs de 08/12 juntos (1.056 no `main` de 08/12) |
| `make portao-regressao` | "Aprovado: nenhum modelo piorou" |
| `npm test` | 13 testes do Vitest passam |
| `npm run build` | `✓ built` |

Um teste que falhar entra no relatório com o erro copiado e o motivo; não se apaga teste para passar.

## 4. Subir o app

Em três terminais, com o Ollama aberto:

```bash
make backend                  # http://127.0.0.1:8000
make worker                   # carrega os modelos e aquece a LLM antes da 1ª tarefa
make frontend                 # http://127.0.0.1:5173
```

| Etapa | Aprovado quando |
|---|---|
| backend | `curl -s 127.0.0.1:8000/ready` devolve 200 |
| worker | o log mostra "modelos aquecidos" (desligar: `WORKER_AQUECER=0`) |
| frontend | a página abre e o login funciona |

**Variáveis de desempenho:** `LLM_KEEP_ALIVE` (padrão `1h`) define por quanto tempo o Ollama mantém o modelo carregado
depois de cada pergunta.

## 5. Validação de cada parte

| Parte | Comando | Aprovado quando | Saída |
|---|---|---|---|
| Tempo por etapa | `uv run --group worker python -m avaliacao.latencia.medir --rotulo <nome>` | as 15 perguntas terminam, sem erro grave a mais que a rodada anterior | `avaliacao/latencia/resultados/` |
| Quatro configurações (LLM, +RAG, +reranker, +verificador) | `make configuracoes` | relatório gerado; leva horas no M4, não rode antes da demo | `avaliacao/configuracoes/resultados/` |
| Leitura de foto (OCR) | `uv run --group worker python -m avaliacao.multimodal.gerar_conjunto` e depois `... avaliar_leitura --sufixo <nome>` | recusa de foto ruim com precisão e recall 1,0; CER ≤ 0,05 nas fotos aceitas (reproduzido em 08/12: CER 0,023 a 0,036) | `avaliacao/multimodal/resultados/` |
| Ensaio dos 5 passos da demo | `uv run python -m avaliacao.ensaio.ensaio_api --foto-boa F --foto-ruim F` (backend e worker no ar) | os 6 passos com "sim" (reproduzido em 08/12: 6 de 6, de 0,2 s a 104 s por passo) | `avaliacao/ensaio/resultados/` |
| Limpeza do fim do prazo | `uv run --env-file .env python -m worker.manutencao --simular` | mostra o que apagaria no S3 e no banco, sem apagar | terminal |

## 6. Registrar resultados sem expor dados

- Nunca copie o `.env`, a `DATABASE_URL` ou tokens para issues, PRs ou relatórios.
- Os relatórios de latência guardam só o id da pergunta, os tempos e as contagens; o texto das perguntas da demo é
  fictício.
- Fotos e documentos reais ficam fora do Git.

## 7. Problemas comuns

| Sintoma | Causa | Solução |
|---|---|---|
| `ModuleNotFoundError: rapidocr` ao ler foto ou PDF escaneado | o pacote não estava declarado até 08/12 | atualize a branch (o `rapidocr` e o `onnxruntime` agora estão no grupo `worker`) e rode o `uv sync` |
| Rodadas no M4 bem mais lentas que o normal | Mac na bateria: a geração da LLM cai ~27% | ligue na tomada antes de medir ou apresentar |
| `ModuleNotFoundError: langsmith` nos testes legados | faltou o grupo `legado` no `uv sync` | rode o `uv sync` da seção 2 |
| `missing "=" after "postgresql+psycopg://..."` | a URL do SQLAlchemy foi passada direto ao psycopg | o código já converte; em scripts novos, troque `postgresql+psycopg://` por `postgresql://` |
| 1ª pergunta ~12 s mais lenta | o Ollama descarregou o modelo | o worker aquece ao subir; aumente `LLM_KEEP_ALIVE` se necessário |
| `brew install` sem permissão | Homebrew de outro usuário | instale o uv pelo script da seção 1 |
