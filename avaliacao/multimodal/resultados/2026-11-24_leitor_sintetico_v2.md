# Leitor multimodal — conjunto sintético (2026-11-24)

Gerado por `python -m avaliacao.multimodal.avaliar_leitura` · conjunto `dados/output/multimodal` (semente 20261124) · 4 documentos fictícios, 1 ou 2 páginas. Referência do CER/WER: texto do PDF nativo lido pelo próprio leitor.

**Recusa de foto ruim:** precisão 0.727, recall 1.0 (24 recusas corretas, 9 fotos boas recusadas, 0 fotos ruins aceitas).

| Modalidade | Esperado | Aceitas | CER | WER | CER se forçado | Tipo | Resultado | Pedidos | Trocados | Artigos | Nomes vazados | ms/página | Motivos |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pdf_nativo | aceitar | 4/4 | 0.000 | 0.000 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 8 | — |
| pdf_escaneado | aceitar | 2/4 | 0.004 | 0.018 | — | 2/2 | 2/2 | 5/7 | 0 | 6/6 | 0 | 1601 | contraste |
| print_tela | aceitar | 2/4 | 0.004 | 0.021 | 0.043 | 2/2 | 2/2 | 5/7 | 0 | 6/6 | 0 | 1301 | contraste |
| foto_boa | aceitar | 4/4 | 0.024 | 0.042 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 1715 | — |
| inclinada_7 | aceitar | 4/4 | 0.024 | 0.042 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 1722 | — |
| inclinada_15 | aceitar | 3/4 | 0.036 | 0.055 | 0.062 | 3/3 | 3/3 | 6/8 | 0 | 9/9 | 0 | 1767 | cortada |
| inclinada_35 | recusar | 0/4 | — | — | 0.037 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 144 | inclinada |
| desfoque_leve | aceitar | 0/4 | — | — | 0.023 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 72 | desfocada |
| desfocada | recusar | 0/4 | — | — | 1.000 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 71 | desfocada |
| sombra_forte | aceitar | 4/4 | 0.024 | 0.048 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 1811 | — |
| escura | recusar | 0/4 | — | — | 0.054 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 89 | escura |
| lavada | recusar | 0/4 | — | — | 0.040 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 77 | contraste |
| baixa_resolucao | recusar | 0/4 | — | — | 0.048 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 18 | resolucao |
| cortada | recusar | 0/4 | — | — | 0.149 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 1550 | cortada |
| duas_paginas | aceitar | 3/3 | 0.127 | 0.153 | — | 3/3 | 2/3 | 9/12 | 0 | 11/11 | 1 | 2697 | — |

## Decisões erradas

- `acordao_gestante` · pdf_escaneado: recusar (esperado aceitar); motivos ['contraste']; CER None
- `acordao_gestante` · print_tela: recusar (esperado aceitar); motivos ['contraste']; CER 0.0801
- `acordao_gestante` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.0793
- `sentenca_jornada_noturna` · pdf_escaneado: recusar (esperado aceitar); motivos ['contraste']; CER None
- `sentenca_jornada_noturna` · print_tela: recusar (esperado aceitar); motivos ['contraste']; CER 0.0064
- `sentenca_jornada_noturna` · inclinada_15: recusar (esperado aceitar); motivos ['cortada']; CER 0.0621
- `sentenca_jornada_noturna` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.0061
- `sentenca_justa_causa` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.0052
- `sentenca_verbas_rescisorias` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.0029
