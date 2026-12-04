# Leitor multimodal — conjunto sintético (2026-11-24)

Gerado por `python -m avaliacao.multimodal.avaliar_leitura` · conjunto `dados/output/multimodal` (semente 20261124) · 4 documentos fictícios, 1 ou 2 páginas. Referência do CER/WER: texto do PDF nativo lido pelo próprio leitor.

**Recusa de foto ruim:** precisão 0.96, recall 1.0 (24 recusas corretas, 1 fotos boas recusadas, 0 fotos ruins aceitas).

| Modalidade | Esperado | Aceitas | CER | WER | CER se forçado | Tipo | Resultado | Pedidos | Trocados | Artigos | Nomes vazados | ms/página | Motivos |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pdf_nativo | aceitar | 4/4 | 0.000 | 0.000 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 10 | — |
| pdf_escaneado | aceitar | 4/4 | 0.023 | 0.042 | — | 4/4 | 3/4 | 10/12 | 0 | 13/13 | 0 | 1933 | — |
| print_tela | aceitar | 4/4 | 0.024 | 0.044 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 1627 | — |
| foto_boa | aceitar | 4/4 | 0.024 | 0.042 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 2023 | — |
| inclinada_7 | aceitar | 4/4 | 0.024 | 0.042 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 2009 | — |
| inclinada_15 | aceitar | 3/4 | 0.036 | 0.055 | 0.062 | 3/3 | 3/3 | 6/8 | 0 | 9/9 | 0 | 2034 | cortada |
| inclinada_35 | recusar | 0/4 | — | — | 0.037 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 167 | inclinada |
| desfoque_leve | aceitar | 4/4 | 0.023 | 0.043 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 2000 | — |
| desfocada | recusar | 0/4 | — | — | 1.000 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 86 | desfocada |
| sombra_forte | aceitar | 4/4 | 0.024 | 0.048 | — | 4/4 | 4/4 | 10/12 | 0 | 13/13 | 0 | 2075 | — |
| escura | recusar | 0/4 | — | — | 0.054 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 107 | escura |
| lavada | recusar | 0/4 | — | — | 0.040 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 89 | contraste |
| baixa_resolucao | recusar | 0/4 | — | — | 0.048 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 26 | resolucao |
| cortada | recusar | 0/4 | — | — | 0.149 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 1745 | cortada |
| duas_paginas | aceitar | 3/3 | 0.127 | 0.153 | — | 3/3 | 2/3 | 9/12 | 0 | 11/11 | 1 | 3009 | — |

## Decisões erradas

- `sentenca_jornada_noturna` · inclinada_15: recusar (esperado aceitar); motivos ['cortada']; CER 0.0621
