# V0.7.8 — rochas e materiais contínuos

Perfil original rock-v1: A7_ORGANIC_ROCK_RECIPE_V1, A7_ORGANIC_ROCK_BATCH_V1, A7_ORGANIC_ROCK_SAMPLE_V1. Independente de surface-v1, wood-v1 e foliage-v1. CPU NumPy, sem malhas, pixels externos ou estilo de jogo. Receitas com seed, família, size, rx, ry, angle, depth, irregularity, roughness, moss_coverage, moss_relief, edge_softness, stone, moss, light, ambient.

Contorno harmônico irregular, quatro escalas de ruído de valor interpolado, fissuras locais ou estratos conforme família. Frequência fina atenuada em resolução baixa. O campo de mistura de materiais usa quantil no suporte e transição suave; cobertura nominal não é garantia de porcentagem exata de pixels. Zero e um são extremos explícitos. O musgo acrescenta micro-relevo dentro do suporte; recolorir não altera altura, máscara, normal ou material. Sem simulação física ou certificação artística.

Train: weathered_oval, moss_cluster. Validation: stratified_rock. Test: fractured_mass. Separação por fórmula neste perfil; NÃO implica independência de conceitos com outros perfis (pedras anteriores compartilham princípios geométricos). Não usar test para ajuste de parâmetros, seleção de modelos ou revisão de desenvolvimento. Auditoria de integridade re-renderiza todos os splits apenas para checar hashes, sem avaliação neural.

Mapas: image RGBA, mask L, depth uint16 relativo ao depth declarado, normal RGBA, materials L (0 fundo, 1 pedra, 2 musgo dominante), albedo RGB e blend L (0 pedra, 255 musgo, valores intermediários; fundo zero identificado pela máscara). Os mapas de mistura não representam segmentação de imagem de referência. A auditoria reconhece o perfil via registro existente.

```sh
python -m a7_dataset.organic_batch --profile rock-v1 --count 24 --seed 729 --size 96 --review --output out/rock
python -m a7_dataset.organic_audit out/rock
```

CI gera 12 exemplos sintéticos, audita e publica exclusivamente PNGs, receitas e mapas de treino, folha e recibo. Não promove nem treina. Consumo por Asset Forge, integração do painel e treinador orgânico continuam pendentes. O agente deste repositório não altera Asset Forge. Próximo: exportação supervisionada de parâmetros orgânicos com domínio/splits verificados e piloto PyTorch comparado a baseline de treino.
