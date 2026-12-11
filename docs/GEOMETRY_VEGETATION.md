# Lote 008 — hierarquias geométricas de vegetação (V0.9.7)

Contratos A7_VEGETATION_REQUEST_V1, A7_VEGETATION_CORPUS_V1, A7_VEGETATION_SAMPLE_V1 e A7_PLANT_HIERARCHY_V1. Dez hábitos esquemáticos: broadleaf, conifer, willow, palm, shrub, fern, reed, grass_tuft, climbing_vine e flowering_stem. Não representam espécies reais, nem simulação de crescimento.

Entrada: família e oito parâmetros explícitos (altura, espalhamento, inclinação, largura do caule, comprimento e largura relativa de folha, escala de ramificação e de raiz). Seed e índice somente em proveniência; nenhum alvo entra na entrada. O alvo é uma árvore de nós com uma base, quatro segmentos de caule, ramos primários, secundários nas seis famílias indicadas, duas cadeias de raízes, folhas e cabeça floral esquemática na família correspondente. Ramos e raízes são regiões preenchíveis independentes de tubos Bézier, com discos nos pivôs; raios são limitados pelo menor segmento incidente e taper por papel/profundidade. Folhas são lentes pontudas de duas cúbicas com largura positiva, eixo do segmento terminal e âncora interna a 20% do comprimento. Contatos ligam partes por IDs e coordenadas. Não calcular união global, colisão entre partes, oclusão, material, iluminação, solo, textura, PNG, RGB, física ou animação. Não prometer arte pronta ou anatomia botânica.

Plano 1000 exemplos, 800 treino (8001–8004), 200 validação (9801), 20 por família/grupo. Protocolo intra-domínio, não OOD; separação por grupos, hashes, deduplicação exata de entrada/registro e regeneração de cada split. IDs, receitas e famílias antigas inalterados. Reutiliza funções originais de contorno do lote 007; não importa bibliotecas ou exemplos externos. Testes previstos: árvore sem ciclos, comprimentos, raios, contato, fechamento e limites das curvas, âncora interna, 256 combinações extremas dos oito parâmetros por família, replay, separação dos splits e adulteração.

## Geração explícita

```sh
python -m unittest discover -s tests -p test_geometry_vegetation.py -v
python -m workers.pool run --plan workers/plans/curriculum-008.json --output out/curriculum-008
python -m workers.pool status --output out/curriculum-008 --verify
```

Python 3.11, CPU, stdlib para este lote. Workflow somente manual como no lote 007; nenhum disparo solicitado no GitHub. A geração e os testes ainda aguardam recibo de execução. Total confirmado permanece 6000; lotes 007/008 preparados (2000 planejados). Não promover dados nem iniciar treino. Próximo: rochas, terreno, relevo e conexão entre elementos.
