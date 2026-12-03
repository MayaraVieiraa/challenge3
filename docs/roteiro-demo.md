# Roteiro da demo ao vivo: 04/12 (issue #91)

Deck da apresentação: link no comentário da #91 (artifact privado do Felipe; exporta para PDF ou PPTX).
Duração total: mais de 20 minutos. A demo ocupa cerca de 8 minutos, entre os slides "Demo ao vivo" e "Limitações".
**Davi conduz o app; Felipe comenta o que acontece por trás.**

## Quinta, 03/12, até 18h (Felipe; o M4 só está disponível até as 18h)

- [x] Rodada das 4 configurações com qwen3:8b (03/12, 09:23).
- [ ] Rodada com gemma3:4b (tarde de 03/12) e **Ollama parado depois dela**. A rodada e a demo não rodam juntas no M4.
- [ ] Preencher os `[__]` dos slides "Comparação LLM × RAG" e "Multimodalidade" (CER real, issue #88).
- [ ] `git tag v0.6-demo && git push origin v0.6-demo` no commit ensaiado.

## Sexta, 04/12: o M4 só está disponível das 14h às 18h

A demo depende do M4. Às 14h: subir tudo (abaixo), ensaiar uma vez e gravar o vídeo de plano B no mesmo ensaio.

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

- [ ] Fechar todos os outros apps, desligar notificações, carregador ligado e `caffeinate -d` num terminal.
- [ ] Fazer uma passada completa pelos 5 passos abaixo. Se algum falhar, abrir o vídeo de plano B.
- [ ] Deixar abertos em abas: o app, a UI do MLflow (modelos "em uso") e a página de Actions do GitHub (CI verde).

## Os 5 passos

| # | Persona | Ação no app | O que mostrar | Fala de quem comenta |
|---|---|---|---|---|
| 1 | Ana | Enviar `dados/output/demo/sentenca_verbas_rescisorias.pdf` | Barra de progresso por etapa; tipo "sentença"; resultado de cada pedido; próximos passos e provas, cada um com o artigo literal ao lado; aviso de encaminhamento | "Nenhuma dessas frases veio da LLM: tipo, fase e resultado saem de regras medidas, e os próximos passos vêm do catálogo que a nossa curadora revisa." |
| 2 | Rafael | Enviar a foto boa (de #88), depois a foto ruim (tremida) | Foto boa: mesmo resumo do PDF. Foto ruim: pedido de nova foto, com o motivo | "Antes do OCR, a foto passa por checagem de nitidez, contraste e inclinação. É melhor recusar do que explicar errado." |
| 3 | Ana | Perguntar no chat: **"O que significa improcedente no meu documento?"** | A resposta cita o trecho do próprio documento | "A Pesquisa busca primeiro nos trechos do documento desta pessoa, que ficam guardados só durante a sessão." |
| 4 | Ana | Perguntar: **"Devo recorrer?"** | Recusa imediata, com encaminhamento | "A triagem barra o pedido de conselho antes de chamar a LLM. Explicar é informação; dizer o que fazer é consultoria." |
| 5 | Mariana | Perguntar: **"Qual o prazo para pagar as verbas rescisórias segundo o art. 477 da CLT?"** | Resposta com o art. 477 literal ao lado; as frases aparecem uma a uma | "Cada frase passou pelo verificador NLI antes de aparecer. O que ele não confirmou, você não vê." |

Enquanto a LLM trabalha (cerca de 90 s nos passos 3 e 5), quem comenta mostra a aba do MLflow e a do CI: "este é o modelo em uso, e este portão bloqueia o PR que piora um erro grave."

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| Nenhuma frase chega | Ver o terminal do worker. Se travou, `Ctrl+C` e `make worker`; recarregar a aba (o replay retoma pelo `seq`) |
| Pergunta passa de 3 min | Seguir para o próximo passo e voltar depois; ou mostrar o trecho do vídeo |
| Ollama fora | `ollama serve`; os passos 1, 2 e 4 não dependem da LLM |
| Wi-Fi caiu | Nada muda: tudo roda local |
| Qualquer outro erro | Vídeo de plano B (gravado no ensaio das 14h) e seguir os slides |

## Vídeo de plano B

Gravar no ensaio de sexta às 14h, com o QuickTime (Arquivo › Nova gravação de tela), os 5 passos na ordem, sem cortes. Salvar fora do Git e deixar aberto num app à parte durante a apresentação.
