# Lote 014 — cavidades e recortes curvos (V0.9.13)

Contratos A7_CURVED_CUTOUT_REQUEST_V1, A7_CURVED_CUTOUT_CORPUS_V1, A7_CURVED_CUTOUT_SAMPLE_V1 e A7_CURVED_CUTOUT_REGION_V1. Implementação original Python 3.11 stdlib, inspirada conceitualmente pelas operações de região estudadas no lote 011, sem incorporar Skia ou outras bibliotecas.

Entrada: retângulo hospedeiro e 1–8 recortes em coordenadas inteiras normalizadas pela grade 1000000. Cada recorte é uma lente entre dois gráficos Bézier de mesmo grau (2 ou 3), eixo X crescente afim compartilhado, extremos coincidentes e espessura estritamente positiva nos coeficientes Bernstein internos. O fecho convexo dos controles prova contenção estrita ou contato restrito à borda superior/inferior. Intervalos X de recortes devem ser estritamente separados, inclusive em bordas opostas. Rejeitar entradas fora deste domínio. Não resolver recortes cruzados, tangências entre recortes, recortes laterais, arbitrários, booleanas gerais ou formas auto-intersectantes.

Alvo: diferença regularizada, um anel externo com entalhes integrados, anéis internos de orientação oposta, fill_rule nonzero, comandos Canvas quadráticos/cúbicos originais sem achatamento e áreas racionais exatas. Para largura W e grau n, área da lente = W * soma dos coeficientes de espessura / (n+1). Área final = área hospedeira menos a soma dos recortes. Pontos de controle exatos em grade; floats usados somente para comandos Canvas normalizados. A geometria não define textura, iluminação, alpha raster, acabamento ou profundidade.

Dez famílias: cavidade quadrática, cúbica, assimétrica, duas cavidades, três cavidades, entalhe superior quadrático, inferior cúbico, dois entalhes superiores, entalhes opostos, combinação de cavidade e entalhes. São esquemas geométricos úteis a elmos, escudos, roupas, janelas e objetos vazados, não receitas finais desses itens.

1000 exemplos planejados: 800 treino (14001–14004), 200 validação (14901), 20/família/grupo. Intra-domínio, não avaliação OOD. Entrada não contém família, medidas ou resultado. Deduplicação exata de entradas e registros, hashes, replay isolado por split. Testes escritos para área racional independente de fixtures, orientação e área dos comandos via integração numérica de Green (oráculo de teste somente), invariância de ordem, rejeições, geração, adulteração e isolamento.

```sh
python -m unittest discover -s tests -p test_geometry_curved_cutouts.py -v
python -m workers.pool run --plan workers/plans/curriculum-014.json --output out/curriculum-014
python -m workers.pool status --output out/curriculum-014 --verify
```

Workflow somente manual; sem CI solicitado, sem execução de treino ou alteração VPS. Total 14000 exemplos planejados, 6000 confirmados previamente; lotes 007–014 aguardam geração e validação. Próximo: suavização orgânica, depois revisão de cobertura Terrania e planejamento de geração em shards.
