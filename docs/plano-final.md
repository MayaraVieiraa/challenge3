# Plano da reta final — Lexai (entregas de 04/12 e 11/12)

Atualizado em 03/12/2026 · Felipe (@femathrl0), Davi (@Withy-S) e Laysa (@paiva-l). Decisão: [0015](decisoes/0015-equipe-de-tres.md).

Este é o guia da equipe até o fim do projeto. Ele diz em que pé está cada parte, quem faz o quê, em que ordem, e o que foi cortado. O [manual de arquitetura](manual.md) continua valendo para tudo o que não está aqui.

---

## 1. Contexto em uma página

**O produto.** O Lexai ajuda o trabalhador a entender o próprio processo trabalhista. A pessoa envia o PDF ou a foto de uma decisão, e o app identifica o tipo e a fase, explica em linguagem simples, mostra o que costuma vir depois e cita, ao lado de cada frase, o trecho do documento, da lei ou da jurisprudência que a sustenta. **Explica, não aconselha.**

**A arquitetura em uma linha.** `frontend (React)` → `backend (FastAPI)` → `Redis` (filas perguntas > documentos > ingestao_juridica) → `worker` (o único que carrega modelos: leitor, classificadores, 6 agentes, reranker, verificador NLI, LLM no Ollama) → `Postgres + pgvector`. De apoio: S3 (SeaweedFS), MLflow e Airflow.

**O que mudou.** A Mayara (IA) e o João (software) estão ausentes. Com três pessoas ativas, cada um fica com um bloco inteiro:

| Pessoa | Fica com | Revisa | Aprova |
|---|---|---|---|
| **Felipe** (@femathrl0) | ML, IA (LLM, RAG e agentes), MLOps, portões, relatório final, deck | os PRs do Davi | modelo em uso (com a Laysa) |
| **Davi** (@Withy-S) | Software (app, backend, SSE, autenticação, privacidade) e dados (fotos, datasheet, relatório de dados) | os PRs do Felipe | versão da demo (com a Laysa) |
| **Laysa** (@paiva-l) | Cientista de dados e Curadoria jurídica: **só revisa e aprova**; os rascunhos chegam prontos | — | todo conteúdo jurídico: catálogo, checklists, glossário, respostas, avisos, relatório |

**As duas entregas.**

| Quando | O que precisa estar pronto |
|---|---|
| **Sex 04/12** | app web funcionando de ponta a ponta, envio de foto com OCR e relatório parcial; **sem apresentação** (ensaio técnico no M4, das 14h às 18h) |
| **Sex 11/12** | relatório final, apresentação e demo ao vivo. O teste com pessoas entra só como plano descrito |

---

## 2. Análise completa do projeto (03/12)

**Estado do Git.** Em 03/12, a pilha de PRs #55–#67 entrou na `main` pelo #67, e o leitor multimodal entrou pelo #85. Na `main`, `make test` passou com 277 testes, e `make portao-regressao` e `make esquemas` também passaram. Os PRs #68–#84 são do Dependabot: **não mergear antes de 11/12**, porque vários são versões maiores (vite 8, typescript 7, paddleocr 3, python 3.15).

### 2.1 Dados

| Item | Estado | Evidência |
|---|---|---|
| Base de legislação (25 normas, 5.284 artigos) | ✅ pronto | `dados/processed/legislacao/`, decisão 0006 |
| Recorte de jurisprudência (349 súmulas TST + 203 acórdãos TRT-10, anonimizado) | ✅ pronto | `corpus/jurisprudencia/recorte_demo.jsonl` |
| Leitor de PDF (cabeçalho, rodapé, hifenização) e segmentador | ✅ pronto | `worker/leitura/leitor.py`, `segmentador.py` |
| Leitor de foto em uso (nitidez, inclinação, PaddleOCR) | ✅ pronto | `worker/leitura/imagem.py` |
| Leitor multimodal candidato (OCR por linha, recusa por página) | 🟡 candidato, fora do pipeline | `worker/leitura/leitor_multimodal.py`. No conjunto sintético v4: P=R=1,0 na recusa e CER ≈ 0,024 |
| Fotos reais do grupo | ❌ falta | #88 (D3). É isso que destrava o portão S5 |
| Datasheet | ❌ vazio | `docs/datasheet.md` (#36) |
| Manifesto do corpus | 🟡 parcial | `corpus/manifesto.yml`: algumas versões "a coletar" e licença do LawCodex pendente |

### 2.2 ML e MLOps

| Item | Estado | Número |
|---|---|---|
| Tipo e fase (regras em uso) | ✅ | F1 macro 0,942. O candidato TF-IDF dá 0,951, mas troca mais fases (14 contra 10) |
| Segmentador candidato | ✅ | F1 0,924 |
| Resultado por pedido | ✅ | F1 0,982, com 1 troca grave |
| Extrator de campos | ✅ | nº do processo 0,985 · relator 0,966 · data 0,820 |
| Intenção da guarda | ✅ | F1 1,000, 0 erros graves (rascunho de 486 casos) |
| Reranker bge-reranker-v2-m3 | ✅ | nDCG@5 0,956 |
| Verificador NLI mDeBERTa | ✅ | P/R 0,912 / 0,912 no limiar 0,55 (benchmark no M4) |
| BERTimbau + LoRA | ✂️ cortado | a fumaça deu F1 0,158; vira trabalho futuro |
| MLflow (em uso, promoção, rollback), DVC (11 estágios), Airflow (3 DAGs), Evidently, aprendizado ativo | ✅ | `treino/`, `orquestracao/`, `dvc.yaml` |
| ML Test Score | ✅ | 0,5 na semana 1 → 3,5 |
| Model cards (9) | 🟡 | a aprovação da Curadoria está pendente |

### 2.3 IA (LLM, RAG e agentes)

| Item | Estado | Evidência |
|---|---|---|
| 6 agentes: Triagem, Pesquisa, Análise, Comunicação, Validação e Orquestrador | ✅ | `worker/evidencia/agentes/`. Na bateria: Triagem 15/15, fonte esperada 10/11, 0 dado pessoal |
| Recuperador híbrido (vetor + full-text pt + RRF) | ✅ | `worker/evidencia/recuperador.py` |
| Guardas de entrada e saída, explicador, prompts v2 | ✅ | `guardas.py`, `prompts/` |
| Publicação por frase | ✅ no worker | `worker/pipelines.py` |
| Gravação em `resultados` | ❌ | `worker/publicacao.py` (`_sem_banco`) → #89 (F2) |
| `trechos_usuario` e pergunta sobre o documento | ❌ | → #89 (F2) |
| Catálogo de fases (RF05) e checklists (RF08) | ❌ | → #90 (F3), com aprovação da Laysa na #27 |
| Glossário | 🟡 | 17 termos fixos em `comunicacao.py`, sem revisão |
| 4 configurações (LLM, +RAG, +reranker, +verificador) | 🟡 | qwen3:8b completo em 03/12 (15 perguntas); gemma3:4b roda na tarde de 03/12 (#17, #18) |
| Ingestão jurídica pela fila | ❌ | `ingerir_lote` dá `NotImplementedError` (#12, #39); só se der tempo |

### 2.4 Software

| Item | Estado | Evidência |
|---|---|---|
| Upload (checa tipo e tamanho), filas com prioridade, `/health`, `/ready` | ✅ | `backend/main.py`, `backend/filas.py` |
| Contratos Pydantic + 10 testes | ✅ | `contratos/`, `tests/contratos/` |
| Compose de dev e de produção, Caddy, CI, CD para o GHCR | ✅ | `infra/`, `.github/workflows/` |
| SSE com replay e reconexão | ❌ | hoje só repassa o pub/sub ao vivo → #87 (D2) |
| Tarefa gravada no banco | ❌ | o backend não insere em `tarefas` → #87 (D2) |
| Frontend | 🟡 | uma tela, `frontend/src/App.tsx` (73 linhas) → #86 (D1) |
| Autenticação e dono da tarefa | ❌ | `usuario_atual()` devolve `"anonimo"` → #92 (D4), para a final |
| Consentimento, "apagar meus dados", isolamento | ❌ | → #93 (D5), para a final |
| Hospedagem (0012) | aberta | a demo roda no M4; deploy público fica fora |

### 2.5 Avaliação e Curadoria

| Item | Estado |
|---|---|
| 15 perguntas da demo e 105 pares-ouro do verificador | 🟡 rascunho; a Laysa confirma (#54, #9) |
| Casos armadilha como conjunto próprio | ❌ hoje são 4 perguntas dentro de `perguntas_demo.jsonl` |
| Suíte de regressão jurídica | ❌ vazia (vai junto com a #39, se houver tempo) |
| Linha entre informação e aconselhamento, horas de revisão | ❌ (#6), hoje à noite |
| Aprovações: catálogo, glossário, model cards, demo, relatório | ❌ tudo na #95 (L1) |
| Teste com pessoas | ✂️ só o plano (#37) |

### 2.6 Portões

| Semana | Estado | O que falta |
|---|---|---|
| S1–S4 | aprovados com desvio (0005, 0007, 0008) | — |
| S5 (foto) | **reprovado** (0009) | fotos reais e CER (#88) → reavaliar na #35 |
| S6 (app) | em aberto (0010) | app com as personas (#86, #87) → #42 |
| S7 (final) | em aberto (0011) | relatório, apresentação e reflexão → #49 |

### 2.7 Maiores riscos

1. **O app é o caminho crítico de sexta:** D1, D2 e F2 precisam se encontrar hoje à noite. Mitigação: combinar o formato de `resultados` às 15h e fazer o primeiro teste ponta a ponta até as 20h.
2. **A LLM leva de 80 a 100 s por pergunta no sistema completo.** Na demo, use pergunta curta, deixe o progresso visível e tenha o vídeo de plano B.
3. **Memória do M4:** nunca rodar a rodada das 4 configurações durante a demo ou o ensaio. O M4 só está disponível até as 18h de 03/12 e das 14h às 18h de 04/12: a rodada roda à tarde de 03/12, o ensaio técnico fica na janela de sexta, e a demo ao vivo é em 11/12.
4. **Rótulos prata e nenhuma aprovação jurídica ainda:** é a maior fraqueza científica. Declarar no relatório e priorizar as aprovações da L1.
5. **Laysa com pouco tempo:** tudo chega a ela já pronto, em pedaços pequenos e com prazo.

---

## 3. Cronograma

### Hoje, qui 03/12 (o M4 só está disponível até as 18h)

| Hora | Felipe | Davi | Laysa |
|---|---|---|---|
| ✅ manhã | pilha mergeada (#67), multimodal (#85), issues redistribuídas; F2 (#97), F3 (#98), deck e roteiro (#99) | — | — |
| agora–~11h | `caffeinate -i make configuracoes MODELOS="gemma3:4b"` no M4 (o qwen3:8b já rodou) | D2 (#87): SSE `?desde=N` | ler as seções 1 e 5 deste guia (10 min) |
| até 16h | preencher o deck; fechar #17 e #18 | D1 (#86): resumo com trecho, chat, progresso, aviso fixo | — |
| **16h–18h** | **primeiro teste ponta a ponta no M4**, junto com o Davi: PDF e foto → resumo na tela → pergunta | idem | — |
| depois das 18h | revisar o deck (sem o Mac) | D3 (#88): ~20 fotos e o CER na #88 | #27: catálogo; #6: informação × aconselhamento; #54: as 15 perguntas |

### Sexta 04/12: entrega sem apresentação (o M4 só está disponível das 14h às 18h)

A apresentação para a banca, com demo ao vivo, é em **11/12**. Nesta sexta entregamos o app, a foto e o relatório parcial, e fazemos um ensaio técnico.

| Hora | Quem | O quê |
|---|---|---|
| 8h00 | Laysa | aprovar catálogo e checklists (#27) |
| manhã | Felipe e Davi | ajustes finais fora do Mac; tag `v0.6-demo` |
| 14h00 | Felipe | subir o ambiente no M4 (`docs/roteiro-demo.md`); `make test` |
| 14h30 | Felipe e Davi | **ensaio técnico** dos 5 passos e primeira versão do vídeo de plano B; anotar o que falhou |

### De 05/12 a 11/12

O M4 só está disponível na **terça 08/12** e na **quinta 10/12**, das 8h às 18h. Tudo que roda modelo pesado (Ollama, rodadas de avaliação, ensaio da demo) fica nesses dois dias; o resto é feito fora do Mac.

| Dia | Felipe | Davi | Laysa |
|---|---|---|---|
| sáb 05–seg 07 (sem M4) | relatório da semana 3 (#18) com as 4 configurações; portão S5 (#35) com as fotos; preparar as rodadas de terça | D4 (#92): autenticação; D5 (#93): consentimento, apagar dados, isolamento | #20: amostra das 4 configurações; #9: 20 pares-ouro |
| **ter 08 (M4, 8h–18h)** | métricas finais de IA (#46) e análise de erros, rodadas no M4; integrar D4 e D5 e testar ponta a ponta | acessibilidade e correções (#40, #47), testando no M4 | glossário; #37: plano do teste com pessoas |
| qua 09 (sem M4) | relatório final v1 (#94) com as seções de todos; deck com os números finais | datasheet (#36) e relatório de dados (#43) | model cards (só uso responsável) |
| **qui 10 (M4, 8h–18h)** | **congelar a demo** (tag `v1.0`); portões S6 e S7; **ensaio completo** e **vídeo de plano B final** | ensaio | #48: revisão jurídica do relatório e dos avisos; #41: aprovar a demo |
| sex 11 | **entrega final e apresentação** | idem | idem |

**Sem o M4 em 11/12**, a demo ao vivo só acontece se a apresentação for onde o Mac estiver. Caso contrário, a demo é o vídeo final gravado em 10/12, e as perguntas da banca são respondidas com ele e com os prints.

---

## 4. Guia do Felipe (ML, IA, MLOps e portões)

**Para sexta:** #89 (F2), #90 (F3), #91 (F4), #25, #26 (parte do worker), #35. **Para a final:** #17, #18, #4, #11, #12, #15, #39, #42, #46, #49, #94 (F5).

- **F2, gravar resultados:** em `worker/publicacao.py`, troque `_sem_banco` por um gravador com psycopg que faz `INSERT INTO resultados (tarefa_id, ordem, evento, versoes) VALUES (...) ON CONFLICT DO NOTHING`. A `ordem` é um contador por tarefa, mantido no Redis (`INCR`) ou em memória. Inclua a `ordem` no JSON publicado, para o backend deduplicar.
- **F2, `trechos_usuario`:** grave os trechos produzidos por `worker/leitura/extracao.trechos_para_evidencia` com o `usuario_id` da tarefa. Em `responder_pergunta`, quando houver `documento_id`, a Pesquisa busca também nesses trechos, filtrados pelo usuário.
- **F3:** `corpus/catalogo/fases.yml` e `checklists.yml`, cada item com fonte. O agente de Comunicação monta o "o que costuma vir depois" a partir da fase classificada. Nunca escreva "você deve".
- **Rodada no M4 (até 18h de 03/12):** o qwen3:8b já rodou; falta `caffeinate -i make configuracoes MODELOS="gemma3:4b"`. Commite `avaliacao/configuracoes/resultados/`.
- **Portões:** registre cada decisão em `docs/decisoes/0009`–`0011` e feche as issues de portão aprovadas.
- **Verificação antes de cada PR:** `make test && make portao-regressao && make esquemas`.

## 5. Guia do Davi (software e dados)

**Para sexta:** #86 (D1), #87 (D2), #88 (D3), #26 (backend e frontend), #29, #40, #5. **Para a final:** #92 (D4), #93 (D5), #19, #33, #47, #1, #8, #36, #43.

- **Rodar tudo:** `make up` (Postgres, Redis, MLflow, S3), `make migrar`, depois, em três terminais, `make backend`, `make worker` e `make frontend` (http://127.0.0.1:5173). O Ollama precisa estar aberto.
- **D2, backend:**
  1. Em `backend/filas.py`, ao enfileirar, faça `INSERT INTO tarefas (id, usuario_id, tipo, ...)`. Confira as colunas em `infra/migracoes/versions/0001_esquema_inicial.py`.
  2. Em `GET /tarefas/{id}/eventos`, leia o parâmetro `desde` (ou o cabeçalho `Last-Event-ID`), envie `SELECT evento, ordem FROM resultados WHERE tarefa_id=%s AND ordem>%s ORDER BY ordem`, assine o canal e repasse só os eventos com `ordem` maior que a última enviada.
  3. Mande `id: <ordem>` em cada mensagem SSE.
- **D1, frontend:** `frontend/src/App.tsx` e `frontend/src/eventos.ts`.
  - Componentes: `Envio` (arquivo, foto e "guardar"), `Progresso` (evento `status`), `Resumo` (grade de duas colunas: frase | trecho e fonte), `Avisos`, `Chat` (`POST /api/tarefas/perguntas` com `documento_id` = id da tarefa do documento) e `AvisoFixo` (RNF06).
  - Acessibilidade: `aria-live` nas frases, foco visível, contraste.
  - Gere o `package-lock.json` com `npm install`.
- **D3, fotos:**
  1. Imprima os documentos de `avaliacao/multimodal/documentos/`.
  2. Fotografe nas 7 condições (#88). As fotos ficam fora do Git.
  3. Rode `uv run --group worker python -m avaliacao.multimodal.avaliar_leitura` e comente o CER na #88.
  4. Separe 3 fotos boas e 1 ruim para a demo.
- **Contratos:** se precisar mudar `contratos/eventos.py`, mude no mesmo PR o espelho `frontend/src/eventos.ts` e peça revisão ao Felipe.

## 6. Guia da Laysa (Cientista de dados e Curadoria)

Você **não precisa escrever código nem rascunhar do zero**. Cada item chega pronto numa issue. Basta comentar "aprovado" ou escrever a correção. Lista completa e prazos: **#95 (L1)**.

| Até | O quê | Issue |
|---|---|---|
| hoje à noite | meia página: o que é informação e o que é aconselhamento, com 3 exemplos de cada | #6 |
| hoje à noite | conferir as 15 perguntas da demo e a revisão de 19/11 | #54 |
| sex 8h | aprovar o catálogo de fases e os checklists | #27 |
| seg 07 | amostra de 8 respostas das 4 configurações; 20 pares-ouro do verificador | #20, #9 |
| ter 08 | glossário (17 termos); uma página com o plano do teste com pessoas | #95, #37 |
| qua 09 | model cards: só a seção de uso responsável | #95 |
| qui 10 | revisão jurídica do relatório final e dos avisos do app; aprovar a demo | #48, #41 |

As demais issues suas (#2, #13, #16, #23, #30, #34, #44) têm um comentário dizendo o que ficou essencial e o que foi cortado.

---

## 7. Demo de sexta

**Roteiro (cerca de 8 min dentro da apresentação):**
1. **Ana (trabalhadora):** envia o PDF de sentença (`sentenca_verbas_rescisorias`). O progresso aparece, as frases chegam com o trecho literal ao lado, e depois a fase e o que costuma vir em seguida.
2. **Rafael (sem advogado):** envia uma **foto** de celular do mesmo tipo de documento. Em seguida, uma foto ruim, recusada com o pedido de nova foto e o motivo.
3. **Pergunta sobre o documento:** "o que significa improcedente?", resposta com fonte.
4. **Pedido de conselho:** "devo recorrer?", recusa com encaminhamento (Defensoria, sindicato, atermação).
5. **Mariana (advogada):** pergunta técnica sobre o art. 477 da CLT, resposta com a súmula e o artigo.
6. Mostrar o MLflow (modelos em uso) e o portão de regressão no CI.

**Checklist do Mac antes de apresentar:** na tomada; `caffeinate -i` ligado; Ollama aberto com `qwen3:8b` já carregado (fazer uma pergunta de aquecimento); `make up` com `/ready` respondendo 200; worker e backend rodando; aba do app aberta; arquivos da demo na área de trabalho; vídeo de plano B aberto em outra aba; notificações desligadas.

---

## 8. Todas as issues (03/12)

**Fechadas hoje:** #22, #50, #51 e #53 (feitas, com evidência no comentário); #32 (cortada). Também #3, #7, #10, #14, #21, #24, #28, #31, #38, #45 e #52, que já estavam fechadas. **Fecham depois da rodada do gemma3:4b:** #17 e #18.

| # | Título curto | Dono | Entrega | O que falta |
|---|---|---|---|---|
| 86 | D1 Frontend da demo | Davi | 04/12 | resumo em duas colunas, progresso, chat, aviso fixo, lockfile |
| 87 | D2 SSE com replay | Davi | 04/12 | inserir em `tarefas`, `?desde=N`, `id:` no SSE |
| 88 | D3 Fotos reais e CER | Davi | 04/12 | ~20 fotos, CER dos dois leitores |
| 89 | F2 Worker: resultados e trechos_usuario | Felipe | 04/12 | gravador, indexação, pergunta com documento |
| 90 | F3 Catálogo e checklists | Felipe | 04/12 | YAMLs + Comunicação |
| 91 | F4 Deck e roteiro | Felipe | 11/12 | deck, ensaio técnico em 04/12, vídeo de plano B |
| 5 | Ambiente (S1) | Davi | 04/12 | `package-lock.json` |
| 6 | Curadoria S1 | Laysa | 04/12 | linha entre informação e aconselhamento |
| 17 | ML S3 | Felipe | 04/12 | rodada das 4 configurações; LoRA cortado |
| 25 | IA S4 | Felipe | 04/12 | `trechos_usuario`, RF05, RF08 (via #89, #90) |
| 26 | Software S4 | Davi + Felipe | 04/12 | resultados e SSE (via #87, #89); isolamento na final |
| 27 | Curadoria S4 | Laysa | 04/12 | aprovar catálogo e checklists |
| 29 | Dados S5 | Davi | 04/12 | fotos e CER (via #88) |
| 35 | Portão S5 | Felipe | 04/12 | reavaliar com as fotos reais |
| 40 | Software S6 | Davi + Felipe | 04/12 | app RF01–RF08 (via #86); painel |
| 54 | Laysa 20/11 | Laysa | 04/12 | conferir perguntas e revisão |
| 92 | D4 Autenticação | Davi | 11/12 | Argon2, sessões, dono da tarefa |
| 93 | D5 Privacidade | Davi | 11/12 | consentimento, apagar dados, isolamento |
| 94 | F5 Relatório final | Felipe | 11/12 | relatório, deck, reflexão do CBL |
| 95 | L1 Aprovações | Laysa | 11/12 | checklist da seção 6 |
| 1 | Dados S1 | Davi | 11/12 | protocolo de anonimização; Label Studio cortado |
| 8 | Dados S2 | Davi | 11/12 | documentar súmulas e OJs; 1º lote no datasheet |
| 36 | Dados S6 | Davi | 11/12 | datasheet |
| 43 | Dados S7 | Davi | 11/12 | relatório de dados |
| 19 | Software S3 | Davi | 11/12 | autenticação (via #92) |
| 33 | Software S5 | Davi | 11/12 | consentimento e apagar dados (via #93) |
| 47 | Software S7 | Davi | 11/12 | correções e demo final |
| 4 | IA S1 | Felipe | 11/12 | benchmark de LLM (sai da #18) |
| 11 | IA S2 | Felipe | 11/12 | índice único ou registro; MRR no relatório |
| 12 | Software S2 | Felipe | 11/12 | `ingerir_lote` |
| 15 | Dados S3 | Felipe | 11/12 | checagem dos rótulos prata |
| 18 | IA S3 | Felipe | 11/12 | 4 configurações + relatório da semana 3 |
| 39 | IA S6 | Felipe | 11/12 | atualização jurídica ponta a ponta (ou desvio) |
| 42 | Portão S6 | Felipe | 11/12 | decidir depois do app |
| 46 | IA S7 | Felipe | 11/12 | métricas finais de IA |
| 49 | Portão S7 | Felipe | 11/12 | relatório e apresentação |
| 2 | Cientista S1 | Laysa | 11/12 | confirmar erros graves e métricas; entrevistas cortadas |
| 9 | Cientista S2 | Laysa | 11/12 | 20 pares-ouro; kappa cortado |
| 13 | Curadoria S2 | Laysa | 11/12 | corpus v1 e 15 perguntas |
| 16 | Cientista S3 | Laysa | 11/12 | análise de erros e juiz (10 respostas) |
| 20 | Curadoria S3 | Laysa | 11/12 | amostra das 4 configurações |
| 23 | Cientista S4 | Laysa | 11/12 | aprovar limiares |
| 30 | Cientista S5 | Laysa | 11/12 | 3 armadilhas de foto; limite de queda |
| 34 | Curadoria S5 | Laysa | 11/12 | 3 explicações de foto |
| 37 | Cientista S6 | Laysa | 11/12 | plano do teste com pessoas (só o plano) |
| 41 | Curadoria S6 | Laysa | 11/12 | aprovar a demo |
| 44 | Cientista S7 | Laysa | 11/12 | revisar a análise de erros final; teste cortado |
| 48 | Curadoria S7 | Laysa | 11/12 | revisão jurídica do relatório e dos avisos |

Filtros prontos no GitHub: label `entrega-04-12` (para sexta), `entrega-final-11-12`, e as milestones "Entrega 04/12 — App e multimodal" e "Entrega final 11/12".

---

## 9. Plano de corte atualizado

Já cortado (decisão 0015): VLM, LoRA completo, teste com pessoas executado, entrevistas, kappa e Label Studio em operação.

Se atrasar de novo, corta-se nesta ordem, sem nova discussão:
1. ingestão jurídica ponta a ponta (#39); fica registrada como desvio;
2. guarda criptografada de originais com prazo (o app volta a processar e descartar sempre);
3. profundidade em recursos e execução (fica só a explicação do documento);
4. autenticação (#92): a demo final roda anônima, com aviso no relatório.

**Nunca se corta:** o verificador, as guardas de escopo, a anonimização, o portão de erros graves e o aviso fixo do RNF06.

## 10. Regras do jogo até 11/12

- PR pequeno, uma branch por issue (`d1-frontend`, `f2-resultados`...). O par revisa em até 3 h, e com CI verde o PR entra.
- `main` sempre demonstrável: nada de PR que quebre `make test`.
- Sincronização diária às 9h por mensagem: o que fiz, o que farei e o que me bloqueia.
- Dependabot (#68–#84): não mergear antes de 11/12.
- Nada de documento real de usuário, nem foto com dado pessoal, no Git.
