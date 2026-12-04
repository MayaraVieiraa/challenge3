# Revisão prévia de conteúdo jurídico (04/12/2026)

Para a Curadoria (Laysa) e a equipe. Esta revisão foi feita com apoio de IA, conferindo os textos contra a base de
legislação e as súmulas do repositório. **Não é a aprovação jurídica**: nada foi marcado como aprovado.

## Decidir antes da demo

| # | Onde | Achado | Situação |
|---|---|---|---|
| 1 | Checklist de jornada | Citava "mais de 10 empregados" (texto da Súmula 338, I). O art. 74, § 2º, da CLT, com a Lei 13.874/2019, fala em mais de 20. O mesmo catálogo trazia os dois números. | Frase reescrita sem o número. **Conferir.** |
| 2 | Catálogo, sentença | A frase sobre atuar sem advogado omitia que a Súmula 425 também exclui ação rescisória, ação cautelar e mandado de segurança. | Frase completada. **Conferir.** |
| 3 | Resposta sobre o art. 477 (passo 5 da demo) | Disse que o atraso gera "multa de 160 BTN por trabalhador". É a multa administrativa do § 8º; a frase omitiu a multa devida ao empregado, no valor do salário, salvo mora causada por ele. Pode levar a pessoa a erro. | **Não corrigido.** Evitar essa pergunta ou corrigir a geração antes da demo. |
| 4 | "Devo recorrer?" (passo 4) | Saiu uma frase só ("O recurso ordinário deve ser feito dentro de 8 dias"), com 4 removidas. O roteiro promete embargos e recurso. "Deve ser feito" pode soar como orientação. | **Não corrigido.** |
| 5 | Foto (passo 2) | A leitura de foto falha: `paddleocr` não está instalado e não há versão para o Python 3.14. | **Bloqueia o passo 2.** |

## Glossário

Há dois glossários diferentes: 13 termos na tela (`frontend/src/telas.tsx`) e 17 usados pela Comunicação
(`worker/evidencia/agentes/comunicacao.py`). Nas definições não encontrei erro que mude um direito. Pontos para decidir:

| Termo | Sugestão |
|---|---|
| Recurso ordinário | A definição fala só de sentença; o art. 895, II, também prevê o recurso contra decisões originárias dos Tribunais Regionais. |
| Súmula | "Entendimento consolidado do TST": dizer "de um tribunal; aqui, em geral, o TST". |
| Justa causa | Citar a base (art. 482 da CLT) e evitar "algumas verbas" sem dizer que variam. |
| Estabilidade | Há estabilidades com regras próprias; dizer "em regra". |
| Os dois glossários | Unificar numa fonte só, com a referência de cada termo. |

## Catálogos

- Conferidos no texto: arts. 74, 192, 391-A, 477, 879, 880, 884, 895, 897-A e 899 da CLT; Súmulas 338, 425 e 462.
- Não conferidos: arts. 73, 223-B, 818, 896 e 897.
- Sugestão: no item de insalubridade, citar a perícia (art. 195).
- `corpus/catalogo_fases.yml`, servido pela API, não tem fonte por frase (#127). Unificar antes de aprovar.

## Avisos do app

| Aviso | Observação |
|---|---|
| Aviso fixo (não substitui advogado, Defensoria ou atermação) | Adequado. |
| Aceite no cadastro (novo) | Revisar o texto. O aceite não é gravado no servidor. |
| Opção de guardar o documento (nova) | Diz "com prazo para exclusão"; a rotina que apaga no fim do prazo não foi verificada. |
| Apagar meus dados (novo) | Revisar o texto. Registros operacionais e cópias de segurança não foram auditados. |
| Documento sem conta | Com banco ligado, quem tiver o identificador aleatório de uma tarefa anônima pode lê-la durante a sessão. |

## Model cards

Onze cards, com os três novos (#129: LLM e os dois motores). A seção "Uso responsável" é rascunho em todos.

## Relatório final

- Preenchida, como rascunho, a parte de contas e privacidade da seção 9.
- Continuam abertos: seções 2 (informação × aconselhamento), 4, 6 (análise de erros), 7 (CER), 10 e 13.
- O cabeçalho e a seção 11 falam em equipe de três; o plano de contribuições de 04/12 volta a atribuir tarefas a Mayara e João. Conferir.
- "0 erros graves" é um proxy por regras de superfície; o achado 3 passou por ele. Dizer isso ao citar o número.

## Roteiro da demo: teste de ponta a ponta de 04/12 (documento fictício)

| Passo | Resultado | Tempo |
|---|---|---|
| 1. PDF da sentença | Funcionou: 19 frases, com próximos passos | 96 s |
| 2. Foto boa e foto ruim (geradas por software) | Falhou nas duas (achado 5) | — |
| 3. Multa do art. 477 no documento | Funcionou: documento e Súmula 462 | 74 s |
| 4. "Devo recorrer?" | Respondeu com encaminhamento, incompleto (achado 4) | 125 s |
| 5. Prazo do art. 477 | Prazo correto; frase problemática (achado 3) | 71 s |
| Isolamento e exclusão | Outra conta e anônimo: 403; exclusão completa da conta de teste | — |

Os cliques na interface não foram testados; o teste usou a API pelo mesmo endereço que o app usa.

**Subir o ambiente nesta máquina:** o `uv` não está instalado (usar `.venv/bin/python`) e o Postgres do projeto usa a
porta 15433, porque o banco antigo ocupa a 15432.
