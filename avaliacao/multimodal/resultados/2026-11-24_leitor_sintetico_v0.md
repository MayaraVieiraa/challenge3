# Leitor multimodal — conjunto sintético (2026-11-24)

Gerado por `python -m avaliacao.multimodal.avaliar_leitura` · conjunto `dados/output/multimodal` (semente 20261124) · 4 documentos fictícios, 1 ou 2 páginas. Referência do CER/WER: texto do PDF nativo lido pelo próprio leitor.

**Recusa de foto ruim:** precisão 0.655, recall 0.792 (19 recusas corretas, 10 fotos boas recusadas, 5 fotos ruins aceitas).

| Modalidade | Esperado | Aceitas | CER | WER | CER se forçado | Tipo | Resultado | Pedidos | Trocados | Artigos | Nomes vazados | ms/página | Motivos |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pdf_nativo | aceitar | 4/4 | 0.000 | 0.000 | — | 4/4 | 3/4 | 10/12 | 0 | 13/13 | 4 | 8 | — |
| pdf_escaneado | aceitar | 2/4 | 0.145 | 0.192 | — | 2/2 | 1/2 | 1/7 | 0 | 3/6 | 2 | 1426 | contraste, desfocada |
| print_tela | aceitar | 2/4 | 0.104 | 0.134 | 0.128 | 2/2 | 0/2 | 5/7 | 0 | 6/6 | 2 | 1133 | contraste, desfocada |
| foto_boa | aceitar | 3/4 | 0.079 | 0.105 | 0.113 | 3/3 | 2/3 | 5/11 | 0 | 8/10 | 3 | 1490 | pouco_texto |
| inclinada_7 | aceitar | 3/4 | 0.075 | 0.074 | 0.100 | 3/3 | 3/3 | 9/11 | 0 | 10/10 | 3 | 1456 | pouco_texto |
| inclinada_15 | aceitar | 3/4 | 0.647 | 0.800 | 0.702 | 3/3 | 3/3 | 3/11 | 0 | 8/10 | 3 | 1482 | pouco_texto |
| inclinada_35 | recusar | 3/4 | 0.217 | 0.188 | 0.296 | 3/3 | 3/3 | 8/11 | 0 | 9/10 | 3 | 1514 | pouco_texto |
| desfoque_leve | aceitar | 2/4 | 0.013 | 0.026 | 0.121 | 2/2 | 1/2 | 5/7 | 0 | 6/6 | 2 | 1400 | desfocada |
| desfocada | recusar | 0/4 | — | — | 0.992 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 64 | desfocada |
| sombra_forte | aceitar | 3/4 | 0.055 | 0.091 | 0.080 | 3/3 | 2/3 | 5/11 | 0 | 9/10 | 3 | 1552 | pouco_texto |
| escura | recusar | 0/4 | — | — | 0.055 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 88 | desfocada, escura |
| lavada | recusar | 0/4 | — | — | 0.052 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 73 | contraste, desfocada |
| baixa_resolucao | recusar | 0/4 | — | — | 0.082 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 10 | resolucao |
| cortada | recusar | 2/4 | 0.162 | 0.204 | 0.184 | 2/2 | 1/2 | 0/4 | 0 | 5/6 | 2 | 1281 | cortada, pouco_texto |
| duas_paginas | aceitar | 3/3 | 0.119 | 0.147 | — | 3/3 | 2/3 | 8/12 | 0 | 11/11 | 4 | 2127 | — |

## Decisões erradas

- `acordao_gestante` · pdf_escaneado: recusar (esperado aceitar); motivos ['contraste', 'desfocada']; CER None
- `acordao_gestante` · print_tela: recusar (esperado aceitar); motivos ['contraste', 'desfocada']; CER 0.171
- `acordao_gestante` · foto_boa: recusar (esperado aceitar); motivos ['pouco_texto']; CER 0.1134
- `acordao_gestante` · inclinada_7: recusar (esperado aceitar); motivos ['pouco_texto']; CER 0.0999
- `acordao_gestante` · inclinada_15: recusar (esperado aceitar); motivos ['pouco_texto']; CER 0.7024
- `acordao_gestante` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.1139
- `acordao_gestante` · sombra_forte: recusar (esperado aceitar); motivos ['pouco_texto']; CER 0.0797
- `sentenca_jornada_noturna` · pdf_escaneado: recusar (esperado aceitar); motivos ['contraste', 'desfocada']; CER None
- `sentenca_jornada_noturna` · print_tela: recusar (esperado aceitar); motivos ['contraste', 'desfocada']; CER 0.0841
- `sentenca_jornada_noturna` · inclinada_35: aceitar (esperado recusar); motivos —; CER 0.2186
- `sentenca_jornada_noturna` · desfoque_leve: recusar (esperado aceitar); motivos ['desfocada']; CER 0.1277
- `sentenca_jornada_noturna` · cortada: aceitar (esperado recusar); motivos —; CER 0.2201
- `sentenca_justa_causa` · inclinada_35: aceitar (esperado recusar); motivos —; CER 0.1925
- `sentenca_justa_causa` · cortada: aceitar (esperado recusar); motivos —; CER 0.1034
- `sentenca_verbas_rescisorias` · inclinada_35: aceitar (esperado recusar); motivos —; CER 0.2406
