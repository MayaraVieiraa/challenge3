# Model card — motor A "v3.6" (Laysa), congelado em 03/12/2026

A arquitetura será documentada pela Laysa na [issue #133](https://github.com/femathrl0/Lexai/issues/133). Até lá, a
descrição do fluxo está no início de `worker/evidencia/servico.py` e o registro congelado em
`worker/evidencia/versao_congelada.json`. Este card trata de uso, métricas, limitações e riscos.

**Estado no app: não roda hoje.** Os esquemas `lex_*` não existem, o corpus não foi promovido a `em_uso`, falta o
`llama3.1:8b` e `complementar.py` lê `lex_*` (`docs/mlops/CONTEXTO.md`).

- **Uso pretendido:** responder perguntas de Direito do Trabalho com busca em legislação, jurisprudência e precedentes
  do TST, escolhendo até 2 fontes e redigindo só com elas (`worker/evidencia/servico.py`).
- **Fora do escopo:** perguntas fora do Direito do Trabalho, institucionais e consultas individuais recebem resposta
  fixa, sem LLM (`worker/evidencia/servico.py`). Não aconselha nem promete resultado (bloqueio `promessa_resultado`,
  `worker/evidencia/versao_congelada.json`).
- **Dados:** 111 perguntas e um conjunto externo de 20 (`externo_01`); legislação na versão
  `ec141_2026_notas_divisor`, com os hashes dos conjuntos, do catálogo de precedentes e dos alertas no registro
  (`worker/evidencia/versao_congelada.json`).
- **Baseline comparado:** a versão anterior, v3.5 (mesmo arquivo).

## Métricas

| Métrica | v3.5 | v3.6 | Fonte |
|---|---|---|---|
| Aprovadas pelo validador na 1ª passada, 111 perguntas | 96 | 96 | (`worker/evidencia/versao_congelada.json`) |
| Aprovadas pelo validador na 1ª passada, `externo_01` (20) | 19 | 19 | (`worker/evidencia/versao_congelada.json`) |
| Perguntas em que chamou a ferramenta de busca (111) | — | 13 | (`worker/evidencia/versao_congelada.json`) |
| Fontes novas escolhidas depois da ferramenta (111) | — | 5 | (`worker/evidencia/versao_congelada.json`) |

"Aprovada pelo validador" quer dizer que passou nas checagens automáticas de citação. **Não é medida de qualidade
jurídica** (`docs/legado/estado_integracao.md`). A v3.6 empatou com a v3.5 e foi promovida antes do resultado do juiz
de 27B; a segunda passada e o fallback não foram medidos nela (`worker/evidencia/versao_congelada.json`).

Os números de recuperação e do verificador do [motor B](motor_agentes.md) (nDCG@5 0,956; MRR@10 0,86; NLI 0,912) **não
foram medidos neste motor** e não devem ser atribuídos a ele.

- **Calibração e limiar de abstenção:** não há limiar numérico. O validador v3 bloqueia por: `citacao_inexistente`,
  `consulta_individual_pede_dados`, `consulta_individual_sem_ressalva`, `dispositivo_inconsistente`,
  `norma_fora_das_fontes`, `promessa_resultado`, `resposta_alem_do_escopo`, `sem_fontes` e `sem_marcacao_fonte`
  (`worker/evidencia/versao_congelada.json`). Bloqueada, a resposta passa pela segunda passada e pelo modelo de
  fallback; se nada passar, vira a resposta segura, que indica advogado, Defensoria ou sindicato
  (`worker/evidencia/servico.py`).
- **Erros graves encontrados:** a contagem de erros graves do motor B não foi aplicada a este motor. Na medição de
  02/12 da variante com gatilho, 4 bloqueios novos foram `sem_marcacao_fonte`; a insistência levou ao empate
  (`docs/legado/estado_integracao.md`).
- **Memória e latência no MacBook M4:** não medidas para este motor.

## Limitações

- Não roda no app hoje (ver acima).
- O registro congelado usa `qwen3:8b-q8_0` (`worker/evidencia/versao_congelada.json`); o código registra que a q8_0
  não cabe no orçamento do worker no M4, onde se usa a Q4_K_M (`worker/evidencia/explicador.py`). Os números acima
  não valem automaticamente para a Q4_K_M nem para a versão por API.
- A busca traz a norma pedida quando a ferramenta é chamada, mas o modelo nem sempre decide chamá-la ou escolher a
  fonte certa (`docs/legado/estado_integracao.md`).
- Qualquer mudança em prompt, busca, legislação ou validador quebra o congelamento e exige nova versão
  (`worker/evidencia/versao_congelada.json`; `docs/superpowers/specs/2026-12-03-mlops-design.md`).

## Limitação conhecida

Um advogado revisor avaliou às cegas 25 de 111 respostas geradas pelo Qwen e **reprovou as 25**; o veredito do próprio
juiz LLM de 27B **aprovou as 25** (`dados/relatorios/integracao/juiz/concordancia_humano_27b.csv`). A regra fixa
aplicada sobre as notas do juiz aprovou 15 e concordou com o advogado em 10 (mesmo arquivo). Problemas mais marcados:
citação errada (18 de 25), mecanismo ou regra distorcida (17), ruído na recuperação (14), fonte central ausente (13) e
conteúdo de memória (11) (`dados/relatorios/integracao/juiz/diagnostico_especialista_27b.csv`).

Alcance desta evidência:

- as respostas avaliadas são da **primeira geração (22/11), anterior ao prompt v3**; as regras 16 em diante nasceram
  desse diagnóstico (`worker/evidencia/prompts.py`);
- **a v3.6 não foi revisada pelo advogado**: não se sabe quantos desses erros ela corrigiu;
- 15 vereditos foram marcados e 10 inferidos das observações; há um revisor só
  (`docs/legado/estado_integracao.md`).

## Riscos

| Risco | O que pode acontecer | O que existe hoje | O que sobra |
|---|---|---|---|
| LGPD | Pergunta com dado pessoal chega à LLM | A busca usa a pergunta sanitizada (`worker/evidencia/servico.py`); o registro por pergunta não guarda pergunta nem resposta (mesmo arquivo) | Por API, o desenho exige passar antes pela máscara da Triagem; ainda não implementado (`docs/superpowers/specs/2026-12-03-mlops-design.md`) |
| Alucinação | Norma, número ou regra fora das fontes | Escolha de até 2 fontes, validador v3, segunda passada, fallback e resposta segura | O validador confere citações, não o sentido da frase |
| Texto mostrado antes de validar | A pessoa lê, durante o streaming, um texto que depois é retirado | Decisão registrada: mostrar e, se bloqueado, retirar com aviso (`worker/evidencia/servico.py`) | O que já foi lido não se desfaz |
| Recusa errada | Recusar o que está na base, ou responder sem base | Resposta fixa para os casos fora do escopo; bloqueio `sem_fontes` | Houve recusas por fonte não escolhida (`docs/legado/estado_integracao.md`) |

## Versão e registro

- **Versão:** v3.6, 03/12/2026; modelo `qwen3:8b-q8_0`; `num_ctx` 16384, `num_predict` 1200, `seed` 42, temperatura 0
  (`worker/evidencia/versao_congelada.json`).
- **Run do MLflow / estágio:** congelado, fora de uso no app. `lexai-motor` ainda não registrado
  (`docs/superpowers/specs/2026-12-03-mlops-design.md`).
- **Resultado do portão entre motores:** **pendente** (Felipe preenche após 08/12).
- **Aprovação da Curadoria:** pendente.
