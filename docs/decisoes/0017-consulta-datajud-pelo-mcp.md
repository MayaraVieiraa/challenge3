# 0017 — Consulta de processos no DataJud (MCP e app)

Situação: proposta (falta aprovação do grupo e revisão jurídica).

**Contexto.** A equipe quer puxar informações de processos dos usuários pelo MCP e que a tela "Meu processo" deixe de ser simulada. O manual deixava a consulta automática ao PJe e ao DataJud fora do escopo, e o Lexai ainda não tem login.

**Decisão.** O MCP e o app consultam metadados públicos no DataJud só pelo número informado pela pessoa, só na Justiça do Trabalho, sem guardar o resultado e sem exibir registro com sigilo. A chave fica em variável de ambiente. A consulta automática ao PJe segue fora. No app, a pessoa digita o número a cada consulta e o backend guarda o resultado só em memória, por 5 minutos. Antes de uso com pessoas: testar contra a API real e conferir o termo de uso vigente.

**Alternativa descartada.** Listar processos salvos por conta: sem autenticação e consentimento, uma pessoa veria dados de outra. Acesso ao PJe com credencial: exige integração autorizada pelo tribunal.
