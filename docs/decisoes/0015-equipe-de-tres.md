# 0015 — Equipe de três: redistribuição e cortes

Data: 03/12/2026 · Registro: Felipe. Guia completo em [`docs/plano-final.md`](../plano-final.md).

**Contexto.** A Mayara (Eng. de IA) e o João (Eng. de software) estão ausentes. Faltam a entrega de 04/12 (app web, foto e demo ao vivo) e a entrega final de 11/12 (relatório, apresentação e demo). As issues deles ficaram sem quem as tocasse, e a Laysa, que acumula Cientista de dados e Curadoria, tem pouco tempo livre.

**Decisão.** Felipe fica com ML, IA (LLM e RAG), MLOps e portões. Davi fica com software e dados. Laysa continua com Cientista de dados e Curadoria, e Felipe e Davi preparam os rascunhos para ela só revisar e aprovar. Os pares de revisão passam a ser Felipe ↔ Davi; a Laysa aprova todo o conteúdo jurídico. A pilha de PRs (#55–#67) entrou na `main` em 03/12, e o leitor multimodal entrou como candidato (#85). A demo de 04/12 roda no MacBook M4, sem login. Pelo plano de corte do manual, mais as decisões do grupo de 03/12, ficam **cortados, com desvio registrado**:

1. comparação OCR × VLM (#32);
2. LoRA completo do classificador de tipo: a fumaça deu F1 0,158 contra 0,962 do baseline, e o tema vira trabalho futuro (#17);
3. teste com 5 a 10 pessoas, que entra no relatório só como plano (#37, #44);
4. entrevistas, dupla anotação e kappa de Cohen: os rótulos ficam prata, o que é declarado como limitação (#2, #9);
5. Label Studio em operação (#1);
6. atualização jurídica ponta a ponta pela fila, se não estiver pronta até 09/12 (#39).

Continuam fora do corte, como diz o manual: o verificador, as guardas de escopo, a anonimização, o isolamento por usuário e o portão de erros graves.

**Alternativa descartada.** Manter os cinco cargos esperando a volta dos ausentes. As issues deles ficariam paradas, e o app, que é o maior risco das duas entregas, não teria responsável.
