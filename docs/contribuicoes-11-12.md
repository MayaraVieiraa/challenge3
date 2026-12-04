# Contribuições por membro até a entrega final (11/12)

Escrito em 04/12/2026. **Objetivo:** cada membro deixa uma contribuição própria, visível e verificável no repositório: um PR com o seu nome, revisado por outra pessoa e citado no relatório final. As tarefas ou documentam o que já existe, ou constroem algo que ainda falta. Nenhuma precisa do Mac M4 nem de LLM local, e nenhuma bloqueia a demo.

Além destas, a Laysa continua com a checagem das aprovações jurídicas (#95). As tarefas dela aqui são leves e aproveitam o que só ela pode fazer: explicar o v3.6, que ela construiu, e validar juridicamente o gabarito do portão.

## Quem faz o quê

| Membro | Cargo | Tarefa | Tipo | Revisor | Prazo do PR |
|---|---|---|---|---|---|
| Felipe (@femathrl0) | ML, IA e MLOps | **F6 (#126):** MLOps de ponta a ponta, conforme `docs/superpowers/plans/2026-12-04-mlops.md` | construção | Davi | por fase, até 10/12 |
| Davi (@Withy-S) | Software e dados | **D6 (#127):** unificar os dois catálogos de fases | construção | Felipe | 09/12 |
| Davi (@Withy-S) | Software e dados | **D7 (#128):** "de onde veio esta resposta" na tela (versões, motor, corpus) | construção | Felipe | 09/12 |
| Mayara (@MayaraVieiraa) | Eng. de IA | **M1 (#129):** cartões de modelo dos dois motores de resposta e da LLM | documentação | Felipe | 09/12 |
| Mayara (@MayaraVieiraa) | Eng. de IA | **M2 (#130):** catálogo de prompts com teste de hash | documentação + teste | Felipe | 09/12 |
| João (@joaomarcosmelo2023) | Eng. de software | **J1 (#131):** testes do frontend com Vitest e no CI | construção | Davi | 09/12 |
| Laysa (@paiva-l) | Cientista de dados e Curadoria | **L2 (#133):** documentação do motor v3.6, como funciona e como evoluiu | documentação | Felipe | 09/12 |
| Laysa (@paiva-l) | Cientista de dados e Curadoria | **L3 (#134):** validação jurídica dos 5 casos de regressão de fidelidade | revisão jurídica | Felipe | 09/12 |
| João (@joaomarcosmelo2023) | Eng. de software | **J2 (#132):** guia de execução local e de contribuição, testado numa máquina limpa | documentação | Davi | 09/12 |

## Por que estas tarefas

- **D6 (#127):** é um problema em aberto do `docs/mlops/CONTEXTO.md`. O backend serve `corpus/catalogo_fases.yml`, que não tem fonte, enquanto o worker usa `corpus/catalogo/`, que tem. Hoje, duas pessoas podem ver próximos passos diferentes.
- **D7 (#128):** a rastreabilidade (RNF03) já vem em todo evento `concluido` (`Versoes`), mas a tela não mostra. Mostrar isso transforma o MLOps em algo que a banca vê na demo.
- **M1 (#129):** `docs/model-cards/` cobre os componentes (reranker, NLI, embeddings…), mas não os dois motores que de fato respondem à pessoa nem a LLM.
- **M2 (#130):** os prompts (`prompts/`) são versionados, mas não têm documentação de propósito, mudança entre versões nem uma checagem de que o hash registrado bate com o arquivo.
- **L2 (#133):** o v3.6 é o motor A do portão e a parte que mais merece ser explicada por quem a construiu, mas hoje só tem 20 linhas de README.
- **L3 (#134):** o portão veta qualquer motor que repita um erro grave. Se a resposta "corrigida" de um caso estiver errada, o portão passa a proteger o erro, e só a curadoria pode garantir isso.
- **J1 (#131):** o frontend não tem nenhum teste. O CI só faz o build.
- **J2 (#132):** o caminho "clonar → rodar → testar" só existe espalhado entre `README.md`, `Makefile` e `docs/deploy.md`, e nunca foi testado do zero num Linux sem o M4.

## Regras para todas

1. Uma branch por tarefa (`contrib/<sigla>-<assunto>`, por exemplo `contrib/m1-cartoes-motores`), um PR que fecha a issue e o revisor da tabela.
2. Nada de dado pessoal em exemplo, captura de tela ou log.
3. O CI verde é condição para o merge.
4. O PR termina com 3 a 5 linhas de "o que eu fiz e o que aprendi". Esse texto entra na seção de contribuições do relatório final (#94).
5. Se travar, comente na issue até 08/12. Depois disso, a tarefa é cortada com o desvio registrado, sem prejudicar a entrega.
