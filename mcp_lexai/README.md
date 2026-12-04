# Servidor MCP do Lexai

Permite que um assistente compatível com o [Model Context Protocol](https://modelcontextprotocol.io) (Claude Code,
VS Code, Claude Desktop) use o Lexai. É um cliente da API: triagem, fontes, verificação e avisos são os do app.

## Ferramentas

| Ferramenta | O que faz |
|---|---|
| `verificar_servico` | Diz se API, fila e worker estão no ar |
| `consultar_processo` | Pelo número, busca no DataJud (CNJ) classe, órgão, assuntos e movimentos; não precisa da API local |
| `perguntar` | Responde a uma pergunta trabalhista, frase a frase com fonte; aceita `documento_id` |
| `analisar_documento` | Envia um PDF ou foto desta máquina e devolve a explicação; o `tarefa_id` serve de `documento_id` |
| `acompanhar_tarefa` | Retoma uma tarefa que passou do tempo de espera |

## Como usar

1. Instale a dependência no ambiente do projeto: `uv pip install -r mcp_lexai/requirements.txt` ou `.venv/bin/pip install -r mcp_lexai/requirements.txt` (um `uv sync` remove
   o pacote; repita depois). Ela ainda não está no `pyproject.toml` porque o `uv.lock` está atrás dele, e regravá-lo
   muda outras versões (o `sentence-transformers` do worker cairia de 6.3.0 para 5.7.0). Sem o pacote, os testes
   deste servidor são pulados, inclusive no CI.
2. Suba o projeto: `make up`, `make backend` e `make worker`, com o Ollama aberto.
3. Conecte o cliente:
   - **Claude Code:** abra esta pasta; o `.mcp.json` já declara o servidor (aprove quando perguntar e confira em `/mcp`).
   - **Outros clientes:** comando `<pasta do projeto>/.venv/bin/python`, argumentos `-m mcp_lexai`, variável
     `PYTHONPATH=<pasta do projeto>`.

| Variável | Padrão | Uso |
|---|---|---|
| `LEXAI_API_URL` | `http://127.0.0.1:8000` | endereço do backend |
| `LEXAI_MCP_ESPERA_S` | `600` | quanto cada chamada espera pela tarefa |

## Consulta de processos (DataJud)

Pegue a chave pública vigente em <https://datajud-wiki.cnj.jus.br/api-publica/acesso> e defina `DATAJUD_API_KEY` no
ambiente ou no arquivo `.env` na raiz do projeto, que o git ignora. Não grave a chave em arquivo versionado.

- Só por número, só Justiça do Trabalho. Não há busca por nome ou CPF. Registro com sigilo não é exibido.
- Quem sabe o número consulta: o MCP não confere se a pessoa é parte no processo.
- **O MCP não pede conta:** ele usa a chave direto, nesta máquina. A exigência de login vale só para a consulta no app
  (decisão [0022](../docs/decisoes/0022-consulta-datajud.md)).
- O número vai para o CNJ, e o resultado vai para o modelo do assistente.
- **Ainda sem consulta bem-sucedida contra a API real** (só com resposta simulada). Em 04/12/2026, duas tentativas com
  número fictício, com cerca de 2 minutos entre elas, voltaram 429 (excesso de requisições). Antes de usar, leia o
  termo de uso vigente; a versão 1.1 limita a 120 requisições por minuto.

## Privacidade e limites

- O retorno das ferramentas vai para o modelo do assistente, que pode estar na nuvem. Use documentos fictícios ou com
  consentimento da pessoa.
- O documento é enviado com `guardar=false` e nome neutro, e o trecho literal dele não é devolvido. As frases sobre o
  documento são devolvidas.
- A API tem contas, mas o MCP não faz login: perguntas e envios saem como anônimos, sem guarda do documento. Não
  exponha o backend desta máquina na rede.
- As respostas são geradas por IA, podem conter erros e não substituem orientação jurídica.

## Agentes: consulta e explicação

| Agente | Papel | Usa LLM? |
|---|---|---|
| Consulta (`agentes/consulta.py`) | chama `consultar_processo` pelo MCP e entrega os dados, sem interpretar | não |
| Explicador (`agentes/explicador.py`) | monta o resumo e explica cada movimento em linguagem simples | opcional (`--com-ia`), só para movimento fora do glossário |

    .venv/bin/python -m mcp_lexai.agentes <número do processo>
    .venv/bin/python -m mcp_lexai.agentes --exemplo      # dados inventados, sem consultar o DataJud
    .venv/bin/python -m mcp_lexai.agentes <número> --com-ia

Por padrão só o glossário explica; movimento fora dele sai sem explicação. Com `--com-ia`, a LLM local (Ollama,
`LLM_MODELO`) recebe só o nome do movimento; no primeiro teste ela explicou errado "conversão do julgamento em
diligência". Frase com conselho, número, prazo ou promessa
é descartada. As explicações marcadas com `[IA]` não têm fonte, e o glossário ainda precisa de revisão jurídica.
