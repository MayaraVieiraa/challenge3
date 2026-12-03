# Leitor multimodal — conjunto sintético (2026-11-24)

Gerado por `python -m avaliacao.multimodal.avaliar_leitura` · conjunto `dados/output/multimodal` (semente 20261124) · 4 documentos fictícios, 1 ou 2 páginas. Referência do CER/WER: texto do PDF nativo lido pelo próprio leitor.

**Recusa de foto ruim:** precisão 0.727, recall 1.0 (24 recusas corretas, 9 fotos boas recusadas, 0 fotos ruins aceitas).

| Modalidade | Esperado | Aceitas | CER | WER | CER se forçado | Tipo | Resultado | Pedidos | Trocados | Artigos | Nomes vazados | ms/página | Motivos |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pdf_nativo | aceitar | 4/4 | 0.000 | 0.000 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 7 | — |
| pdf_escaneado | aceitar | 2/4 | 0.145 | 0.192 | — | 2/2 | 1/2 | 1/7 | 0 | 3/6 | 0 | 1454 | contraste |
| print_tela | aceitar | 2/4 | 0.104 | 0.134 | 0.128 | 2/2 | 0/2 | 5/7 | 0 | 6/6 | 0 | 1180 | contraste |
| foto_boa | aceitar | 4/4 | 0.085 | 0.112 | — | 4/4 | 1/4 | 1/12 | 0 | 13/13 | 0 | 1592 | — |
| inclinada_7 | aceitar | 4/4 | 0.063 | 0.084 | — | 4/4 | 1/4 | 1/12 | 0 | 13/13 | 0 | 1619 | — |
| inclinada_15 | aceitar | 3/4 | 0.049 | 0.070 | 0.113 | 3/3 | 1/3 | 6/8 | 0 | 8/9 | 1 | 1607 | cortada |
| inclinada_35 | recusar | 0/4 | — | — | 0.068 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 136 | inclinada |
| desfoque_leve | aceitar | 0/4 | — | — | 0.045 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 66 | desfocada |
| desfocada | recusar | 0/4 | — | — | 1.000 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 72 | desfocada |
| sombra_forte | aceitar | 4/4 | 0.090 | 0.121 | — | 4/4 | 1/4 | 1/12 | 0 | 13/13 | 0 | 1629 | — |
| escura | recusar | 0/4 | — | — | 0.051 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 81 | escura |
| lavada | recusar | 0/4 | — | — | 0.068 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 69 | contraste |
| baixa_resolucao | recusar | 0/4 | — | — | 0.075 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 16 | resolucao |
| cortada | recusar | 0/4 | — | — | 0.159 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 1410 | cortada |
| duas_paginas | aceitar | 3/3 | 0.138 | 0.166 | — | 3/3 | 2/3 | 9/12 | 0 | 11/11 | 2 | 2489 | — |

## Decisões erradas

- `acordao_gestante` · pdf_escaneado: recusar (esperado aceitar); motivos ['contraste']; CER None
- `acordao_gestante` · print_tela: recusar (esperado aceitar); motivos ['contraste']; CER 0.171
- `acordao_gestante` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.113
- `sentenca_jornada_noturna` · pdf_escaneado: recusar (esperado aceitar); motivos ['contraste']; CER None
- `sentenca_jornada_noturna` · print_tela: recusar (esperado aceitar); motivos ['contraste']; CER 0.0841
- `sentenca_jornada_noturna` · inclinada_15: recusar (esperado aceitar); motivos ['cortada']; CER 0.1133
- `sentenca_jornada_noturna` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.0356
- `sentenca_justa_causa` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.0052
- `sentenca_verbas_rescisorias` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.0255
