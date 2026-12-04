# prompts/ — Eng. de IA

Um arquivo por versão: `<componente>/vN.md`. Prompt só muda por PR, com a suíte de perguntas verde e amostra revisada pela Curadoria. O id (`explicador/v1`) e o sha256 do texto são gravados em cada resultado (RNF03).

## Catálogo (#130)

| Prompt | Para que serve | O que mudou | Em uso |
|---|---|---|---|
| `analise/v1` | Primeira versão do Agente de Análise: frases curtas, cada uma com o trecho que a sustenta. | — | não (histórico) |
| `analise/v2` | Agente de Análise do sistema multiagente. | Acrescenta: responder a todas as partes; preferir o trecho específico e a regra geral; citar o dispositivo do trecho marcado; manter condição, exceção e responsável; apresentar súmula como entendimento; tratar caso concreto só pela regra geral. | sim (`LEXAI_PROMPT_ANALISE`) |
| `comunicacao/v1` | Primeira versão do Agente de Comunicação: adapta as frases ao público sem mudar o conteúdo. | — | não (histórico) |
| `comunicacao/v2` | Agente de Comunicação do sistema multiagente. | Acrescenta: não trocar quem faz o quê nem as condições; não trocar termos com efeito jurídico diferente. | sim (`LEXAI_PROMPT_COMUNICACAO`) |
| `explicador/v1` | Prompt jurídico original do grupo para o RAG (semana 2). | — | carregado por `worker/evidencia/prompts.py` como v1 |
| `explicador/v3` | Prompt de redação com fontes numeradas do fluxo integrado. | Acrescenta as regras de precedentes, vigência e lei posterior sobre o v1 (ver o diff dos arquivos). | identificador `explicador/v3` em `worker/evidencia/prompts.py`; o texto do motor v3.6 está no próprio módulo e é protegido pelo registro de versão congelada |

Os hashes ficam em [catalogo.yml](catalogo.yml); `tests/worker/test_catalogo_prompts.py` falha se um arquivo mudar, faltar no catálogo ou sumir.
