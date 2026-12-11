# Lote 007 — contornos anatômicos articulados (V0.9.6)

A7_ANATOMICAL_CONTOUR_CORPUS_V1 / A7_ANATOMICAL_CONTOUR_SAMPLE_V1 / A7_ARTICULATED_CONTOURS_V1. Plano de 1000 exemplos, 800 treino e 200 validação, dez famílias do lote 006. Entrada: família, escala, multiplicadores de comprimento, deltas angulares locais e multiplicadores de largura por junta. Sem entregar o contorno-alvo ou coordenadas resolvidas como entrada.

Alvo: esqueleto em repouso e pose, raios por junta, caminhos Canvas fechados em ambas as poses, papéis e contatos. Cada raio é o menor comprimento incidente multiplicado por fator [.18,.34]. Cada osso tem tubo cônico suave com duas laterais cúbicas de largura positiva e quatro quartos de círculo aproximados por Bézier; juntas têm discos de quatro cúbicas. Tangentes coincidentes em direção (G1) nas emendas de cada tubo; não implica continuidade C2. Controles limitados ao canvas; convex hull das cúbicas preserva essa margem. IDs, pivôs, raios e comprimentos mantidos entre repouso e pose. Discos e tubos se sobrepõem nos pivôs; caminhos independentes, união visual é intenção de preenchimento de cada caminho separadamente, não uma booleana calculada. Sem contorno externo global, detecção de colisões, músculos, membranas de asas, anatomia biológica realista, volume, oclusão ou animação temporal. Sem PNG, RGB ou aprovação artística. Validação intra-domínio; seeds 7001–7004 / 9701 disjuntas, hashes, regeneração e deduplicação exata dentro do lote.

Referência de estudo indicada pelo proprietário: [Paper.js](https://github.com/paperjs/paper.js), [Curve.ts](https://github.com/paperjs/paper.js/blob/main/src/path/Curve.ts), [Path.ts](https://github.com/paperjs/paper.js/blob/main/src/path/Path.ts), [offset.ts](https://github.com/paperjs/paper.js/blob/main/src/path/offset.ts). Inspiração conceitual em caminhos, tangentes e offsets; implementação Python original, sem importar código, testes, datasets ou dependências do Paper.js. Nenhuma comparação numérica com Paper.js executada.

## Execução explícita

```sh
python -m unittest discover -s tests -p test_geometry_contours.py -v
python -m workers.pool run --plan workers/plans/curriculum-007.json --output out/curriculum-007
python -m workers.pool status --output out/curriculum-007 --verify
```

Workflow Geometry curriculum batch 007 apenas manual, sem disparo por push. Pedido do proprietário: commit direto na main sem executar CI nesta rodada. Lote 007 ainda não gerado nem homologado; não contar antes de recibo. Lote 006 confirmado: run 48690964653, artifact 16476309453, 800/200; train SHA-256 5085774bbb080398dee0017763607d30209a388526da1f328bc200dd4cff6004; validation SHA-256 eda46389dc96ba105ab5a0ebd4e9ae4edeb2857899db2a8e9ab9ef6ef91e7217. Próximo: vegetação hierárquica com troncos, galhos e folhas, seguida de terrenos. Sem treino ou promoção.
