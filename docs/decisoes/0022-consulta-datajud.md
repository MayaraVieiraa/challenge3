# 0022 — Consulta de processos no DataJud (MCP e app)

Situação: proposta mantida em 04/12/2026 (Mayara); falta o aceite do Felipe e a revisão jurídica da Laysa. Era a 0017
desta branch; o número mudou porque o plano de MLOps reserva as decisões 0017–0021.

**Contexto.** A equipe quer mostrar o andamento do processo na tela "Meu processo" e puxar os mesmos dados pelo MCP. O manual deixava a consulta automática ao PJe e ao DataJud fora do escopo. Desde 04/12 o app tem conta com senha e sessão que expira.

**Decisão.** O MCP e o app consultam metadados públicos no DataJud só pelo número informado pela pessoa, só na Justiça do Trabalho e sem exibir registro com sigilo. No app, a consulta exige conta com os termos aceitos: sem sessão válida o backend responde 401, sem o aceite da versão vigente responde 403, e o modo demonstração não consulta. O servidor grava a versão e a data do aceite. O MCP não pede conta porque roda na máquina de quem o usa, com a chave dessa pessoa. O número vai no corpo do pedido, para não aparecer no endereço nem nos logs de acesso. O resultado não é gravado no banco; fica só na memória do backend por 5 minutos. A chave fica em variável de ambiente. A consulta automática ao PJe e a busca por nome ou CPF seguem fora.

**Alternativa descartada.** Consulta aberta, sem conta: qualquer visitante usaria a chave e o limite de requisições do serviço, sem ninguém responsável pelo uso. Lista de processos salvos por conta: guardaria dado do processo sem necessidade para explicar a fase. Acesso ao PJe com credencial: exige integração autorizada pelo tribunal.

**Antes de abrir ao público.** Conferir no navegador o termo de uso vigente do DataJud, testar contra a API real com um processo que a pessoa possa consultar e fazer a revisão jurídica do aviso na tela e do texto dos termos.
