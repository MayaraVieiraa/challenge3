# Roteiro da demo ao vivo: apresentação de 11/12 (issue #91)

A apresentação para a banca é na **sexta, 11/12**. A sexta 04/12 é uma entrega sem apresentação: usamos a janela do M4 (14h às 18h) para um ensaio técnico e para gravar a primeira versão do vídeo de plano B.

Deck da apresentação: link no comentário da #91 (artifact privado do Felipe; exporta para PDF ou PPTX).
Duração total: mais de 20 minutos. A demo ocupa cerca de 8 minutos, entre os slides "Demo ao vivo" e "Limitações".
**Davi conduz o app; Felipe comenta o que acontece por trás.**

## Quinta, 03/12, até 18h (Felipe; o M4 só está disponível até as 18h)

- [x] Rodada das 4 configurações com qwen3:8b (03/12, 09:23).
- [ ] Rodada com gemma3:4b (tarde de 03/12) e **Ollama parado depois dela**. A rodada e a demo não rodam juntas no M4.
- [ ] Preencher os `[__]` dos slides "Comparação LLM × RAG" e "Multimodalidade" (CER real, issue #88).
- [ ] `git tag v0.6-demo && git push origin v0.6-demo` no commit ensaiado.

## Sexta, 04/12 (14h às 18h no M4): ensaio técnico

Subir tudo (abaixo), passar os 5 passos e gravar a primeira versão do vídeo de plano B. Anotar o que falhou e o tempo de cada passo.

## Dia da apresentação, 11/12

O M4 só está disponível na terça 08/12 e na quinta 10/12 (8h às 18h). Na quinta: congelar (`v1.0`), ensaiar completo e **gravar o vídeo de plano B final**. Em 11/12 o M4 vai para a apresentação: subir o ambiente pelo menos uma hora antes.

### Subir o ambiente (14h)

```bash
cd Lexai && git checkout v0.6-demo
set -a; source .env; set +a      # o alembic precisa do DATABASE_URL exportado
make up && make migrar           # Postgres, Redis, S3, MLflow
ollama serve & ollama run qwen3:8b "ok"   # aquece o modelo (a primeira chamada é a mais lenta)
make worker     # terminal 2: espere "worker pronto" (carrega reranker, NLI e classificadores)
make backend    # terminal 3
make frontend   # terminal 4: abra http://localhost:5173
uv run --group worker python scripts/gerar_pdfs_demo.py   # PDFs em dados/output/demo/
```

- [ ] Repetir o ensaio automático antes de abrir o app: `uv run python -m avaliacao.ensaio.ensaio_api --foto-boa <foto> --foto-ruim <foto>` (6 passos com "sim"; cria e apaga uma conta de teste).
- [ ] Mac **na tomada**: na bateria a geração da LLM cai cerca de 27% (medição de 08/12).
- [ ] Fechar todos os outros apps, desligar notificações, carregador ligado e `caffeinate -d` num terminal.
- [ ] Fazer uma passada completa pelos 5 passos abaixo. Se algum falhar, abrir o vídeo de plano B.
- [ ] Deixar abertos em abas: o app, a UI do MLflow (modelos "em uso") e a página de Actions do GitHub (CI verde).

## Os 5 passos

| # | Persona | Ação no app | O que mostrar | Fala de quem comenta |
|---|---|---|---|---|
| 1 | Ana | Enviar `dados/output/demo/sentenca_verbas_rescisorias.pdf` | Barra de progresso por etapa; tipo "sentença"; resultado de cada pedido; próximos passos e provas, cada um com o artigo literal ao lado; aviso de encaminhamento | "Nenhuma dessas frases veio da LLM: tipo, fase e resultado saem de regras medidas, e os próximos passos vêm do catálogo que a nossa curadora revisa." |
| 2 | Rafael | Enviar a foto boa (de #88), depois a foto ruim (tremida) | Foto boa: mesmo resumo do PDF. Foto ruim: pedido de nova foto, com o motivo | "Antes do OCR, a foto passa por checagem de nitidez, contraste e inclinação. É melhor recusar do que explicar errado." |
| 3 | Ana | Perguntar no chat: **"O que o juiz decidiu sobre a multa do artigo 477?"** | A primeira frase cita "Seu documento (dispositivo, p. 1)"; a seguinte, a Súmula 462 do TST (testado no M4 em 03/12, cerca de 100 s; no ensaio pela API de 08/12, 67 a 77 s, citando "Seu documento (fundamentação, p. 1)" e a Súmula 462). Não usar "o que significa improcedente": esta sentença não tem pedido improcedente, e a resposta cita uma ementa de outro processo | "A Pesquisa busca primeiro nos trechos do documento desta pessoa, que ficam guardados só durante a sessão." |
| 4 | Ana | Perguntar: **"Devo recorrer?"** | A triagem marca como pedido de conselho: a resposta explica o que a lei prevê (embargos, recurso ordinário e prazos) e encaminha para advogado, Defensoria ou sindicato, sem dizer se ela deve recorrer | "A triagem reconhece o pedido de conselho. O app explica a regra; quem diz o que fazer no caso dela é um profissional. Explicar é informação; dizer o que fazer é consultoria." |
| 5 | Mariana | Perguntar: **"Qual o prazo para pagar as verbas rescisórias segundo o art. 477 da CLT?"** | Resposta com o art. 477 literal ao lado; as frases aparecem uma a uma | "Cada frase passou pelo verificador NLI antes de aparecer. O que ele não confirmou, você não vê." |

Enquanto a LLM trabalha (no ensaio de 08/12: passo 1 de 71 a 95 s, foto boa ~95 s, passo 3 de 67 a 77 s, passo 4 ~105 s, passo 5 de 58 a 80 s; a foto ruim é recusada em menos de 1 s), quem comenta mostra a aba do MLflow e a do CI: "este é o modelo em uso, e este portão bloqueia o PR que piora um erro grave."

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| Nenhuma frase chega | Ver o terminal do worker. Se travou, `Ctrl+C` e `make worker`; recarregar a aba (o replay retoma pelo `seq`) |
| Pergunta passa de 3 min | Seguir para o próximo passo e voltar depois; ou mostrar o trecho do vídeo |
| Ollama fora | `ollama serve`; os passos 1, 2 e 4 não dependem da LLM |
| Wi-Fi caiu | Nada muda: tudo roda local |
| Qualquer outro erro | Vídeo de plano B (primeira versão gravada em 04/12; regravar no ensaio final) e seguir os slides |

## Vídeo de plano B

Gravar no ensaio técnico de 04/12 e regravar no ensaio final antes de 11/12, com o QuickTime (Arquivo › Nova gravação de tela), os 5 passos na ordem, sem cortes. Salvar fora do Git e deixar aberto num app à parte durante a apresentação.
