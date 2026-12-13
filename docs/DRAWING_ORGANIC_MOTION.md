# A7_DRAWING_EFFECT_ANIMATION_V2 — movimento orgânico I

Extensão opt-in do clip temporal V1: mesmo conjunto de campos, schema V2 e motion={cycles,strength}. cycles inteiro 1..4, strength finito 0..1. Inicialmente apenas fire/smoke. Tracks existentes continuam opcionais e podem coexistir com motion. Fase normalizada (t*cycles)%1, sem integrar estado e sem trocar seed; strength controla a deformação lateral, não desativa advecção. Para modo estático/legado usar V1. Os contratos estáticos, o exemplo V1, formatos de frame/sequence e API de preview permanecem os mesmos.

Fogo: cisalhamento transversal progressivo com onda viajante na direção de subida; raiz ancorada com combustível fixo, núcleo e silhueta usam a mesma transformação. Brasas avançam ao longo da direção de subida, com idade cíclica e alpha sin²(pi*idade), reciclando em alpha zero. Fumaça: idade cíclica escalonada por ID, centro transportado ao longo do vetor drift, meandro, expansão e dissipação pelo percurso; envelope smoothstep de nascimento e desaparecimento. A ordem de camadas permanece fixa para não alterar IDs/declarações de emissão. Não é ordenação física de partículas, simulação Navier-Stokes, transporte de calor ou volume 3D.

```sh
python -m a7_dataset.drawing_effect_animation --family fire --organic --output out/organic-fire
python -m a7_dataset.drawing_effect_animation --family smoke --organic --output out/organic-smoke
```

organic_example(family) produz clip explícito de 96², 24 frames, 60 ms/frame, 1 ciclo, strength .8, sem tracks de pulsação. Pode ser usado no endpoint de prévia existente; presets do painel continuam V1 nesta etapa. Compatibilidade semântica com o fluxo composto via clip interno V2, mas não homologada com Skia ou Flask. Receitas existentes não são migradas. PNGs não são promovidos.

## Evidência local

48 quadros PNG reais dos dois novos presets, 24/24 distintos por família, sem quadros vazios ou contato com bordas. Endpoint exato, topologia e IDs estáveis. Seam e máximo delta (métrica de auditoria premultiplicada): fogo .02459253/.02794121; fumaça .00425297/.00429750. O seam não excedeu o máximo adjacente nesses estudos; isso não prova qualidade artística. Testes de ancoragem, reciclagem, deslocamento, schema e reprodutibilidade: 3 unittest locais OK em .397 s; regressão anterior de presets 1 unittest OK em .808 s. Comparação extra de todas as 60 respostas V1 (cinco famílias, 12 frames) com módulos originais da main: 60/60 idênticas, incluindo PNG, TS e hashes.

Ambiente local: Python 3.13, NumPy 2.3.5, Pillow 12.3.0, subconjunto de módulos previamente recuperados; adaptador literal mínimo tone. Blobs testados: drawing_fire.py d77ba412fb3f7dfaede9440ad5749bfb27a14409; drawing_smoke.py 501ac467868bb4baddea19764fff1ab7db56b01b; drawing_effect_animation.py 8b88f3267fe688d2f543a06efca1107e12554cba; test_drawing_organic_motion.py 9f9363ead0ec23a651fc43cf638402cbf2bfa232. Sem CI, treino, deploy, homologação integral, aprovação artística ou novas dependências. Próximo: revisar trajetórias e sobreposição de puffs, movimento de água/gosma.
