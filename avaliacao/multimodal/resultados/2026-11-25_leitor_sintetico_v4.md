# Leitor multimodal — conjunto sintético (2026-11-25)

Gerado por `python -m avaliacao.multimodal.avaliar_leitura` · conjunto `dados/output/multimodal` (semente 20261124) · 4 documentos fictícios, 1 ou 2 páginas. Referência do CER/WER: texto do PDF nativo lido pelo próprio leitor.

**Recusa de foto ruim:** precisão 1.0, recall 1.0 (24 recusas corretas, 0 fotos boas recusadas, 0 fotos ruins aceitas).

| Modalidade | Esperado | Aceitas | CER | WER | CER se forçado | Tipo | Resultado | Pedidos | Trocados | Artigos | Nomes vazados | ms/página | Motivos |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| pdf_nativo | aceitar | 4/4 | 0.000 | 0.000 | — | 4/4 | 4/4 | 12/12 | 0 | 13/13 | 0 | 10 | — |
| pdf_escaneado | aceitar | 4/4 | 0.023 | 0.042 | — | 4/4 | 3/4 | 12/12 | 0 | 13/13 | 0 | 3156 | — |
| print_tela | aceitar | 4/4 | 0.024 | 0.044 | — | 4/4 | 4/4 | 12/12 | 0 | 13/13 | 0 | 2599 | — |
| foto_boa | aceitar | 4/4 | 0.024 | 0.042 | — | 4/4 | 4/4 | 12/12 | 0 | 13/13 | 0 | 3392 | — |
| inclinada_7 | aceitar | 4/4 | 0.024 | 0.042 | — | 4/4 | 4/4 | 12/12 | 0 | 13/13 | 0 | 3482 | — |
| inclinada_15 | aceitar | 4/4 | 0.043 | 0.063 | — | 4/4 | 4/4 | 12/12 | 0 | 13/13 | 0 | 3265 | — |
| inclinada_35 | recusar | 0/4 | — | — | 0.037 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 271 | inclinada |
| desfoque_leve | aceitar | 4/4 | 0.023 | 0.043 | — | 4/4 | 4/4 | 12/12 | 0 | 13/13 | 0 | 3192 | — |
| desfocada | recusar | 0/4 | — | — | 1.000 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 132 | desfocada |
| sombra_forte | aceitar | 4/4 | 0.024 | 0.048 | — | 4/4 | 4/4 | 12/12 | 0 | 13/13 | 0 | 3351 | — |
| escura | recusar | 0/4 | — | — | 0.054 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 166 | escura |
| lavada | recusar | 0/4 | — | — | 0.040 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 139 | contraste |
| baixa_resolucao | recusar | 0/4 | — | — | 0.048 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 40 | resolucao |
| cortada | recusar | 0/4 | — | — | 0.149 | 0/0 | 0/0 | 0/0 | 0 | 0/0 | 0 | 2848 | cortada |
| duas_paginas | aceitar | 3/3 | 0.127 | 0.153 | — | 3/3 | 2/3 | 8/12 | 0 | 11/11 | 1 | 4752 | — |
