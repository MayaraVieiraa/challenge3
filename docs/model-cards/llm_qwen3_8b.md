# Model card — LLM `qwen3:8b` (local no M4 e por API na versão hospedada)

Pesos de terceiros, sem ajuste fino. É a LLM dos agentes de Análise e Comunicação do [motor B](motor_agentes.md) e a
LLM principal do [motor A](motor_v36.md).

- **Uso pretendido:** reescrever em linguagem simples o que está nos trechos recuperados, em saída estruturada (JSON),
  no motor B (`worker/evidencia/agentes/llm.py`).
- **Fora do escopo:** responder sem fontes, aconselhar, prever resultado de processo ou julgar a própria resposta.
- **Dados:** não há treino do grupo. A comparação de configurações usa 15 perguntas
  (`avaliacao/agentes/perguntas_demo.jsonl`).
- **Baseline comparado:** `gemma3:4b`, eliminado na configuração completa por falha operacional (705 s na 1ª pergunta,
  sem resposta); sem RAG, errou as mesmas 4 recusas e teve Flesch 43,7 contra 71,7
  (`avaliacao/configuracoes/relatorio_semana3.md`). Critérios de escolha: decisão
  [0016](../decisoes/0016-criterios-reranker-e-llm.md).

## Duas formas de execução

| | Local (M4) | Por API (versão hospedada) |
|---|---|---|
| Estado | em uso | decidido, ainda não medido (`docs/mlops/CONTEXTO.md`) |
| Onde roda | Ollama, quantização Q4_K_M (`treino/relatorios/memoria_latencia_m4.md`) | mesmo modelo `qwen3-8b`, via OpenRouter ou equivalente (`docs/superpowers/specs/2026-12-03-mlops-design.md`) |
| Texto que sai da máquina | nenhum | a pergunta já mascarada pela Triagem e o que for montado com ela (`docs/mlops/CONTEXTO.md`) |
| Métricas deste card | valem | **não valem** até passar pela avaliação curta; cada backend é uma versão separada de `lexai-motor` (`docs/superpowers/specs/2026-12-03-mlops-design.md`) |

## Métricas (local)

| Métrica | Valor | Fonte |
|---|---|---|
| Geração livre no M4 | 12,1 tok/s | (`treino/relatorios/memoria_latencia_m4.md`) |
| Tempo até o 1º token / processamento do prompt | 22,2 s / 106 tok/s | (`treino/relatorios/memoria_latencia_m4.md`) |
| Memória (`num_ctx` 16384) | 7,31 GB | (`treino/relatorios/memoria_latencia_m4.md`) |
| Análise / Comunicação por pergunta | 70 s / 43 s | (`avaliacao/agentes/resultados/2026-12-01_qwen3-8b_analise-v2.md`) |
| Erros graves (proxy): sozinha / no sistema completo | 117 / 0 | (`avaliacao/configuracoes/relatorio_semana3.md`) |
| Recusa correta: sozinha / no sistema completo | 11/15 / 15/15 | (`avaliacao/configuracoes/relatorio_semana3.md`) |
| Fonte esperada citada: sozinha / no sistema completo | 6/11 / 9/11 | (`avaliacao/configuracoes/relatorio_semana3.md`) |
| Flesch PT: sozinha / no sistema completo | 71,7 / 61,4 | (`avaliacao/configuracoes/relatorio_semana3.md`) |

A velocidade de 12,1 tok/s foi medida sem saída estruturada (`avaliacao/configuracoes/relatorio_semana3.md`). Os
117 erros graves da LLM sozinha são todas as suas frases, contadas pelo proxy por não terem trecho de apoio.

- **Calibração e limiar de abstenção:** a LLM não tem limiar próprio. Temperatura 0, `seed` 42, `num_ctx` 16384,
  `num_predict` 1500 e raciocínio desligado no motor B (`worker/evidencia/agentes/llm.py`). A abstenção é da Triagem,
  da busca e da Validação.
- **Erros graves encontrados:** sozinha, respondeu as 4 perguntas que deviam ser recusadas, inclusive as 2 consultas
  sobre caso individual (`avaliacao/configuracoes/relatorio_semana3.md`).
- **Saída fora do contrato:** se o JSON não valida no esquema, o cliente chama de novo uma vez; se falhar de novo,
  levanta `SaidaForaDoContrato`. Cada chamada tem limite de 300 s (`worker/evidencia/agentes/llm.py`).
- **Memória e latência no MacBook M4:** worker completo com a LLM, 14,67 GB dos 16 GB disponíveis a ele
  (`treino/relatorios/memoria_latencia_m4.md`, máquina de 24 GB com 8 GB de reserva).

## Limitações

- n = 15 na comparação; uma máquina só (`avaliacao/configuracoes/relatorio_semana3.md`).
- Sem os agentes e as guardas, não atende o princípio de que toda frase tem origem.
- Tempo alto no M4: cerca de 100 s por pergunta no sistema completo
  (`avaliacao/configuracoes/relatorio_semana3.md`).
- Determinismo (temperatura 0 e `seed`) não garante a mesma saída entre o Ollama local e uma API.

## Limitação conhecida

Um advogado revisor avaliou às cegas 25 de 111 respostas geradas pelo Qwen (com RAG, primeira geração, 22/11) e
**reprovou as 25**; o veredito do próprio juiz LLM de 27B **aprovou as 25**
(`dados/relatorios/integracao/juiz/concordancia_humano_27b.csv`). Entre os problemas marcados, 11 respostas tinham
conteúdo vindo da memória do modelo e 18 tinham citação errada
(`dados/relatorios/integracao/juiz/diagnostico_especialista_27b.csv`). São respostas anteriores aos dois motores
atuais; nenhum deles foi revisado pelo advogado. 15 vereditos foram marcados e 10 inferidos das observações, com um
revisor só (`docs/legado/estado_integracao.md`).

## Riscos

| Risco | O que pode acontecer | O que existe hoje | O que sobra |
|---|---|---|---|
| LGPD | Na versão por API, texto do usuário vai a um terceiro | Só sai texto mascarado pela Triagem (decisão em `docs/mlops/CONTEXTO.md`) | A máscara cobre CPF, processo, e-mail e telefone (`docs/agentes/arquitetura.md`), não nomes nem relatos; faltam definir provedor e retenção |
| Alucinação | Regra ou número tirado da memória do modelo | Prompt que restringe às fontes e verificação posterior | O prompt reduz, não impede; a checagem automática deixa passar contradições sutis ([verificador_nli.md](verificador_nli.md)) |
| Recusa | Sozinha, não recusa o que deveria | A recusa é feita antes, por regras, na Triagem | A LLM não serve de barreira |
| Indisponibilidade | API gratuita limita chamadas | O desenho deixa a avaliação pesada no M4, com cache por hash (`docs/superpowers/specs/2026-12-03-mlops-design.md`) | A resposta ao usuário depende do provedor |

## Versão e registro

- **Versão:** `qwen3:8b` (8,2 B de parâmetros, Q4_K_M, local). O motor A congelado registra `qwen3:8b-q8_0`
  (`worker/evidencia/versao_congelada.json`).
- **Run do MLflow / estágio:** em uso por configuração (`LLM_MODELO`, `worker/evidencia/agentes/llm.py`); não está em
  `worker/modelos/em_uso.yml`.
- **Resultado do portão entre motores:** **pendente** (Felipe preenche após 08/12).
- **Aprovação da Curadoria:** pendente.
