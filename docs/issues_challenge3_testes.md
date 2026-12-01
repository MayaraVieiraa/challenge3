# Rascunhos de issues — plano de testes do Challenge 3

Este arquivo reúne propostas de issues para publicar no repositório
[MayaraVieiraa/challenge3](https://github.com/MayaraVieiraa/challenge3).
São rascunhos: os status abaixo refletem os registros revisados no projeto
Lexai e devem ser confirmados no ambiente do Challenge 3 antes de fechar cada issue.

## Issue 1 — Validar base de conhecimento e recuperação

**Status inicial:** parcialmente testada em outro ambiente; precisa ser reproduzida no Challenge 3.

### Objetivo

Confirmar que as fontes jurídicas são preparadas e indexadas corretamente e que a busca
recupera evidências pertinentes, inclusive quando não há resposta suficiente na base.

### Tarefas

- [ ] Inventariar fontes, versões, origem, completude e restrições de uso.
- [ ] Validar extração, limpeza, segmentação e metadados.
- [ ] Documentar como reconstruir ou atualizar os índices.
- [ ] Testar busca lexical, semântica e híbrida, conforme suportadas.
- [ ] Incluir perguntas com referência direta, ambíguas e sem resposta na base.
- [ ] Registrar fontes esperadas e recuperadas, métricas e ambiente.

### Critérios de aceite

- Os índices podem ser preparados seguindo instruções reproduzíveis.
- As perguntas de teste têm gabarito de fontes e resultados registrados.
- Quando as evidências forem insuficientes, o sistema sinaliza a limitação em vez de
  apresentar uma resposta como fundamentada.

## Issue 2 — Comparar LLM sem contexto com configurações RAG

**Status inicial:** há comparação anterior documentada; ampliar e reproduzir no Challenge 3.

### Objetivo

Medir o efeito da recuperação e comparar configurações usando perguntas e critérios comuns.

### Tarefas

- [ ] Definir conjunto de perguntas, modelos, prompts e parâmetros.
- [ ] Comparar LLM sem contexto, RAG básico, RAG com decisões e RAG híbrido, conforme
  disponíveis.
- [ ] Ampliar o conjunto de avaliação além da rodada exploratória existente, se houver
  dados e capacidade para isso.
- [ ] Medir correção, fidelidade às fontes, citações, afirmações sem apoio e latência.
- [ ] Fazer revisão humana de uma amostra das respostas.
- [ ] Registrar limitações e a configuração recomendada.

### Critérios de aceite

- A comparação é reproduzível e usa as mesmas perguntas e critérios entre configurações.
- Resultados, ambiente e limitações ficam registrados.
- A recomendação não depende apenas de avaliação automática.

## Issue 3 — Testar separadamente os agentes de Pesquisa, Análise e Comunicação

**Status inicial:** papéis exercitados em uma bateria multiagente; faltam testes isolados no
Challenge 3.

### Objetivo

Verificar os contratos e resultados de cada agente antes de avaliar o trabalho colaborativo.

### Tarefas

- [ ] **Pesquisa:** testar recuperação das fontes esperadas e comportamento sem evidência
  suficiente.
- [ ] **Análise:** verificar que as afirmações derivam das evidências recebidas e que as
  lacunas são reconhecidas.
- [ ] **Comunicação:** avaliar clareza, linguagem acessível e preservação do significado e
  das ressalvas.
- [ ] Testar entradas inválidas, vazias e fora do escopo de cada agente.
- [ ] Registrar exemplos, resultados e falhas por agente.

### Critérios de aceite

- Cada agente tem testes automatizados ou casos de avaliação reproduzíveis.
- A Análise não inventa evidência e a Comunicação não altera o sentido jurídico.
- Falhas e limitações ficam identificadas por agente.

## Issue 4 — Validar o fluxo do sistema multiagentes

**Status inicial:** há execução anterior registrada em outro ambiente; reproduzir e validar
no Challenge 3.

### Objetivo

Confirmar a orquestração, as transferências entre agentes, os bloqueios e a trilha da execução.

### Tarefas

- [ ] Preparar dependências, modelos e fontes no ambiente de execução escolhido.
- [ ] Rodar os testes automatizados do sistema multiagentes.
- [ ] Exercitar casos informativos, fora de escopo, de consulta individual e sem evidência
  suficiente.
- [ ] Testar devoluções, limites de revisão, falhas técnicas e bloqueios.
- [ ] Conferir respostas finais e rastro de execução.
- [ ] Revisar artefatos para evitar dados pessoais, credenciais e arquivos privados.

### Critérios de aceite

- Os cenários definidos têm resultados observáveis e reproduzíveis.
- O sistema não libera resposta bloqueada nem transforma falha técnica em sucesso.
- O rastro permite verificar etapas e fontes sem expor dados sensíveis.

## Issue 5 — Validar leitura multimodal com OCR real

**Status inicial:** há implementação e testes unitários com imagens sintéticas e motor OCR
falso; falta validação representativa com OCR real.

### Objetivo

Verificar a leitura de documentos digitalizados e fotos e assegurar que baixa qualidade seja
detectada antes de gerar respostas.

### Tarefas

- [ ] Testar PDF com texto selecionável e PDF digitalizado.
- [ ] Testar fotos boas, inclinadas, borradas, com pouca iluminação e texto pouco legível.
- [ ] Executar OCR real e comparar a extração com uma transcrição de referência.
- [ ] Conferir texto, confiança, páginas e posições dos blocos reconhecidos.
- [ ] Testar documento sem texto reconhecível e comportamento de pedido de nova imagem.
- [ ] Revisar os limiares com imagens representativas e autorizadas para teste.

### Critérios de aceite

- A qualidade da extração é medida contra referências conhecidas.
- Casos ilegíveis geram aviso ou pedido de nova imagem, sem resposta baseada em texto
  incorreto.
- O conjunto de teste não contém dados pessoais não autorizados.

## Issue 6 — Executar e validar um fluxo ponta a ponta

**Status inicial:** há componentes e execuções em lote documentados; falta confirmar o caso
completo no ambiente do Challenge 3.

### Objetivo

Verificar o caminho do documento ou pergunta até a resposta apresentada ao usuário.

### Tarefas

- [ ] Executar entrada → leitura/OCR → recuperação → análise/geração → validação →
  apresentação.
- [ ] Conferir a correspondência entre evidências recuperadas e fontes citadas.
- [ ] Testar falhas de leitura, busca, geração e validação.
- [ ] Confirmar o comportamento pela interface ou API usada na demonstração.
- [ ] Registrar versões, parâmetros, duração, resultados e limitações.

### Critérios de aceite

- O fluxo completo pode ser repetido com instruções documentadas.
- A resposta final preserva as referências e limitações das etapas anteriores.
- Falhas não são apresentadas ao usuário como resposta válida.

## Issue 7 — Executar a suíte de testes e corrigir regressões

**Status inicial:** existem testes por componente; é necessário executar a suíte no ambiente
atual e consolidar os resultados.

### Objetivo

Estabelecer uma linha de base de testes e corrigir regressões antes da validação final.

### Tarefas

- [ ] Identificar comandos e dependências para testes unitários e de integração.
- [ ] Executar testes por componente e registrar falhas.
- [ ] Corrigir falhas relacionadas ao escopo do Challenge 3.
- [ ] Reexecutar testes afetados e regressões após cada correção.
- [ ] Executar a suíte completa e guardar o resultado.

### Critérios de aceite

- Comandos, ambiente e resultados da execução ficam registrados.
- Testes relevantes passam ou falhas restantes estão documentadas e justificadas.
- Alterações não quebram os fluxos já validados.

## Issue 8 — Avaliar se fine-tuning BERTimbau + LoRA é necessário

**Status inicial:** script e configuração existem em outro ambiente; não há evidência de
rodada completa ou modelo treinado promovido para uso.

### Objetivo

Decidir com base em métricas se o fine-tuning do classificador de tipo/fase melhora o baseline.
Esta issue não se refere ao fine-tuning do LLM gerador.

### Tarefas

- [ ] Confirmar que o classificador e a tarefa fazem parte do escopo do Challenge 3.
- [ ] Conferir qualidade dos rótulos e divisões congeladas de treino, validação e teste.
- [ ] Executar uma rodada pequena para validar o pipeline.
- [ ] Se houver ambiente adequado, executar a rodada completa.
- [ ] Comparar com o baseline em dados de teste não usados no ajuste.
- [ ] Registrar métricas, recursos, limitações e decisão de promover ou não o modelo.

### Critérios de aceite

- A execução é reproduzível e os conjuntos de avaliação não vazam dados de treino.
- O resultado é comparado com o baseline usando métricas previamente definidas.
- A decisão de uso é registrada; não promover o modelo sem evidência de ganho e aprovação.

## Issue 9 — Documentar o passo a passo de execução e validação

**Status inicial:** a consolidar após confirmar os comandos no repositório Challenge 3.

### Objetivo

Permitir que outra pessoa prepare o ambiente, execute as etapas e interprete os resultados.

### Tarefas

- [ ] Documentar pré-requisitos, versões, variáveis de ambiente e dados necessários.
- [ ] Listar comandos na ordem correta para executar cada etapa isoladamente.
- [ ] Documentar execução ponta a ponta, duração aproximada e solução de problemas comuns.
- [ ] Definir critérios de aprovado, reprovado e pendente por etapa.
- [ ] Instruir como registrar resultados sem incluir segredos ou dados pessoais.

### Critérios de aceite

- Uma pessoa da equipe consegue seguir o guia em ambiente limpo.
- Cada etapa produz um resultado verificável e tem critérios de conclusão claros.
- O guia distingue execução histórica de execução reproduzida no Challenge 3.
