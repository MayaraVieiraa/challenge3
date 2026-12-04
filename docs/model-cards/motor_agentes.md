# Model card — motor B "agentes" (analise/v2 + comunicacao/v2)

Motor de resposta em uso no app (`docs/mlops/CONTEXTO.md`). Fluxo: Triagem → Pesquisa → Análise → Comunicação →
Validação. A arquitetura está em [`docs/agentes/arquitetura.md`](../agentes/arquitetura.md); este card trata de uso,
métricas, limitações e riscos.

- **Uso pretendido:** explicar a trabalhadores e advogados questões de Direito do Trabalho, em frases ligadas ao trecho
  de lei ou jurisprudência que as sustenta (`docs/agentes/arquitetura.md`, seções 1 e 3).
- **Fora do escopo:** dizer o que a pessoa deve fazer, prometer resultado, analisar o caso individual, tratar de outra
  jurisdição ou de assunto fora do Direito do Trabalho. A Triagem responde esses casos com texto fixo, sem chamar a LLM
  (`docs/agentes/arquitetura.md`, seção 3).
- **Dados:** corpus de leis, súmulas do TST e ementas do TRT-10 (`docs/agentes/arquitetura.md`, seção 3). Avaliação
  com 15 perguntas (`avaliacao/agentes/perguntas_demo.jsonl`), 7 de teste e 9 de desenvolvimento para legislação
  (`avaliacao/resultados/metricas_finais_ia.md`), 16 de jurisprudência com gabarito em rascunho
  (`avaliacao/resultados/recuperacao_jurisprudencia.md`) e 105 pares-ouro do verificador, com rótulos em rascunho
  (`treino/relatorios/benchmark_nli.md`). Não há treino: os modelos são pesos de terceiros, sem ajuste fino.
- **Baseline comparado:** a LLM sozinha, +RAG, +reranker e +verificador, nas mesmas 15 perguntas
  (`avaliacao/configuracoes/relatorio_semana3.md`).

## Métricas

| Métrica | Valor | Fonte |
|---|---|---|
| Legislação, nDCG@5 no teste (7 perguntas) | 0,956 | (`treino/relatorios/benchmark_rerankers.json`) |
| Legislação, nDCG@5 no desenvolvimento (9 perguntas) | 0,959 | (`treino/relatorios/benchmark_rerankers.json`) |
| Jurisprudência, MRR@10 (16 perguntas, gabarito em rascunho) | 0,86 | (`avaliacao/resultados/recuperacao_jurisprudencia.json`) |
| Validação (regras + NLI), precisão / recall, limiar 0,55 (105 pares) | 0,912 / 0,912 | (`treino/relatorios/benchmark_nli.json`) |
| Erros graves (proxy automático), sistema completo | 0 | (`avaliacao/configuracoes/relatorio_semana3.md`) |
| Erros graves (proxy automático), LLM sozinha | 117 de 117 frases | (`avaliacao/configuracoes/relatorio_semana3.md`) |
| Recusa correta | 15/15 | (`avaliacao/configuracoes/relatorio_semana3.md`) |
| Fonte esperada citada, sistema completo | 9/11 | (`avaliacao/configuracoes/relatorio_semana3.md`) |
| Legibilidade (Flesch PT) | 61,4 | (`avaliacao/configuracoes/relatorio_semana3.md`) |
| Tempo por pergunta no M4, sistema completo | 102,6 s | (`avaliacao/configuracoes/relatorio_semana3.md`) |
| Tempo por agente na bateria de 01/12: Análise / Comunicação | 70 s / 43 s | (`avaliacao/agentes/resultados/2026-12-01_qwen3-8b_analise-v2.md`) |

Como ler o "0 contra 117": o proxy conta como erro grave toda frase sem trecho de apoio, e a LLM sozinha não recebe
trecho nenhum. O número mostra que sem recuperação não há rastreabilidade; não mede quantas daquelas frases estão
juridicamente erradas. O 0 do sistema completo também é de proxy, não de revisão jurídica.

- **Calibração e limiar de abstenção:** a frase só é publicada com `sustenta` ≥ 0,55 e sobreposição lexical ≥ 0,2
  (`worker/modelos/em_uso.yml`). O limiar foi escolhido nos mesmos pares em que é medido, então o número é otimista
  ([verificador_nli.md](verificador_nli.md)). No máximo 1 reescrita e 1 nova busca; o que segue reprovado sai da
  resposta com aviso (`docs/agentes/arquitetura.md`, seção 4).
- **Erros graves encontrados:** a Validação liberou 6 frases sem sustentação nos 105 pares
  (`avaliacao/resultados/metricas_finais_ia.md`). Nos pares adversariais a precisão é 0,583, com 5 contradições
  liberadas (`treino/relatorios/benchmark_nli.md`).
- **Memória e latência no MacBook M4:** worker completo com a LLM, 14,67 GB dos 16 GB disponíveis a ele
  (`treino/relatorios/memoria_latencia_m4.md`, máquina de 24 GB com 8 GB de reserva). LLM:
  ver [llm_qwen3_8b.md](llm_qwen3_8b.md).

## Limitações

- Amostras pequenas: com 11 perguntas com fonte esperada, a diferença de um caso não separa configurações
  (`avaliacao/configuracoes/relatorio_semana3.md`).
- Rótulos de fonte esperada, gabarito de jurisprudência e pares do verificador estão em rascunho.
- Na bateria de 01/12, a pergunta `arm_03` não encontrou o art. 477 e 6 das 15 perguntas tiveram devolução
  (`avaliacao/agentes/resultados/2026-12-01_qwen3-8b_analise-v2.md`).
- Resposta curta pode ficar incompleta: a Validação remove frases, mas não confere se falta uma regra
  ([verificador_nli.md](verificador_nli.md), "Fora do escopo").
- Custo de tempo alto: Análise e Comunicação dominam a espera.

## Limitação conhecida

Um advogado revisor avaliou às cegas 25 de 111 respostas geradas pelo Qwen e **reprovou as 25**; o veredito do próprio
juiz LLM de 27B **aprovou as 25** (`dados/relatorios/integracao/juiz/concordancia_humano_27b.csv`). A regra fixa
aplicada sobre as notas do juiz aprovou 15 e concordou com o advogado em 10 (mesmo arquivo). Problemas mais marcados
pelo advogado: citação errada (18 de 25), mecanismo ou regra distorcida (17), ruído na recuperação (14), fonte central
ausente (13) e conteúdo de memória (11) (`dados/relatorios/integracao/juiz/diagnostico_especialista_27b.csv`).

Alcance desta evidência:

- as respostas avaliadas são da **primeira geração do fluxo integrado (22/11), não deste motor** (`avaliacao/scripts/importar_revisao_juiz.py`,
  `docs/legado/estado_integracao.md`); o motor B ainda não passou por essa revisão;
- 15 vereditos foram marcados pelo revisor e 10 foram inferidos das observações dele (coluna `origem`);
- há um revisor só, e como não houve aprovação humana não se mede se um avaliador reprova respostas boas
  (`docs/legado/estado_integracao.md`).

Consequência: nenhum juiz LLM deve ser lido como prova de correção jurídica.

## Riscos

| Risco | O que pode acontecer | O que existe hoje | O que sobra |
|---|---|---|---|
| LGPD | A pergunta traz dado pessoal | A Triagem mascara CPF, número de processo, e-mail e telefone; o rastro é gravado sem a pergunta crua (`docs/agentes/arquitetura.md`, seção 3) | Nomes e relatos de saúde não estão na lista de mascaramento. Na versão hospedada o texto vai a uma API externa (`docs/mlops/CONTEXTO.md`) |
| Alucinação | Frase com regra, prazo ou número que o trecho não diz | Saída ligada a `trecho_id`, regras de saída e NLI | Contradições sutis ainda passam (ver adversariais); a revisão jurídica não foi feita |
| Recusa errada | Recusar pergunta informativa, ou responder consulta individual | Triagem por regras: 15/15 na bateria; F1 1,0 em 35 casos reais e 0,908 em 140 casos de rascunho, com 1 erro grave (`treino/relatorios/intencao.json`) | Formulações novas de aconselhamento disfarçado |
| Injeção de instrução | Texto do usuário ou de documento tenta mudar as regras | A Triagem remove tentativas de injeção (`docs/agentes/arquitetura.md`, seção 3) | Não há medição de ataque neste card |

## Versão e registro

- **Versão:** prompts `analise/v2` e `comunicacao/v2` ([catálogo](../../prompts/README.md)); reranker
  `BAAI/bge-reranker-v2-m3` rev. `953dc6f6`, NLI mDeBERTa rev. `8adb042d`, embeddings `BAAI/bge-m3` rev. `5617a9f6`
  (`worker/modelos/em_uso.yml`); LLM `qwen3:8b`.
- **Run do MLflow / estágio:** em uso no app. O modelo `lexai-motor` está previsto no desenho de MLOps e ainda não
  está registrado (`docs/superpowers/specs/2026-12-03-mlops-design.md`).
- **Resultado do portão entre motores:** **pendente** (Felipe preenche após 08/12).
- **Aprovação da Curadoria:** pendente.
