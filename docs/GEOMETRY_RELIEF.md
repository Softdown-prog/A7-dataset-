# Lote 009 — rochas, terrenos e relevo (V0.9.8)

Contratos A7_RELIEF_REQUEST_V1, A7_RELIEF_CORPUS_V1, A7_RELIEF_SAMPLE_V1 e A7_HEIGHT_SURFACE_V1. Dez famílias esquemáticas: boulder (rocha arredondada), flat_slab (laje), jagged_rock (rocha irregular), rock_spire (pináculo), hill (colina), ridge (crista), valley (vale), dune (duna), terrace (terraço), basin (bacia).

Entrada: família e seis parâmetros explícitos (raios X/Y, altura, irregularidade, rotação e fase). Seeds/índices só na proveniência, sem usar medidas do alvo como entrada. Coordenadas X direita, Y baixo, Z altura positiva, unidades normalizadas. Rochas: dois anéis radiais correspondentes, centro elevado e perímetro com z=0. Terrenos: grade 7x7, altura analítica amostrada, triangulação com diagonais alternadas. A superfície é linear por triângulo; não é o campo contínuo original, nem uma malha volumétrica fechada. As faces são representação matemática de suporte 2.5D, não ativos Blender nem polígonos impostos ao renderizador 2D.

Alvo: vértices, faces orientadas com normal unitária e z positivo, inclinação, área real e projetada, contorno do perímetro em Canvas 2D, três níveis a 25/50/75% da amplitude de altura com segmentos interpolados por face. Arestas internas compartilhadas e borda explícita; interpolação de mesma aresta com ordem canônica. Segmentos coincidentes são deduplicados, vértice isolado não gera segmento, triângulo coplanar com o nível é omitido; não reconstruir curvas globais fechadas nem declarar topologia de contornos em patamares degenerados. Sem balanços/overhang, cavernas, erosão física, água, cor, luz, textura, PNG ou render. O corpus não prova qualidade artística ou generalização para famílias inéditas.

1000 exemplos planejados: 800 treino (9001–9004), 200 validação (9901), 20 por família/grupo. Intra-domínio, separação de seeds, hashes, rejeição de entrada/registro duplicados, regeneração exata de split independente. Testes previstos: todas as famílias, 64 cantos dos seis parâmetros por família, área e orientação, incidência de arestas e característica de Euler, níveis/continuidade, degenerações, replay, adulteração e isolamento do split.

```sh
python -m unittest discover -s tests -p test_geometry_relief.py -v
python -m workers.pool run --plan workers/plans/curriculum-009.json --output out/curriculum-009
python -m workers.pool status --output out/curriculum-009 --verify
```

Python 3.11, CPU/stdlib. Workflow somente manual. Sem execução solicitada no GitHub, sem alteração da VPS ou treinador. Total confirmado permanece 6000; lotes 007/008/009 planejados (3000). Próximo: composição avançada de terreno/vegetação/equipamentos/construções com relações explícitas, sem misturar contratos anteriores.
