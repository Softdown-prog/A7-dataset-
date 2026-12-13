# A7_DRAWING_EFFECT_ANIMATION_V1

Primeira implementação temporal determinística de fogo, fumaça, água, gosma e orbe. Reutiliza os operadores estáticos do Drawing Lab; não é simulação de fluidos. Receita tem schema, family, recipe (contrato estático intacto), width/height (16..512), frame_count (4..32), frame_duration_ms (20..1000), loop, tracks e wave_cycles. Tracks são mapas de controles escalares autorizados por família para listas [tempo normalizado,valor 0..1], 2..16 chaves estritamente crescentes de 0 a 1, início igual ao valor original, fim igual ao início para loop. Interpolação smoothstep por segmento. Seed, posição, direção, contagem e IDs fixos; não muda aleatoriamente a seed a cada quadro. Água permite 0..4 ciclos inteiros de fase das faixas onduladas, sem alterar o contorno. A fase zero mantém o operador original. A fumaça varia densidade/meandro, não advecta partículas; a gosma varia contorno/viscosidade estilizada, não desloca massa real. Orbe pulsa núcleo e opacidade, sem halo adicional; track de core não pode cruzar zero e criar/remover uma camada.

Loop amostra i/N sem duplicar endpoint; não-loop i/(N-1), com ambos extremos. Tempo de exibição i*frame_duration_ms, duração N*frame_duration_ms. Cenas editáveis, PNG RGBA e TypeScript por quadro gerados pelo renderer existente. Sem interpolação de raster ou resize de quadros; antialias nativo Drawing Lab. O catálogo estático anterior mantém seu contrato; capabilities.drawing_effect_animation anuncia esta API independente. GET /api/v1/drawing-lab/effects/animation-example (fogo); POST /api/v1/drawing-lab/effects/animation-preview com {clip,frame}. Prévia de um quadro, autenticada, sem persistência.

CLI exporta uma sequência em diretório novo, um quadro por vez:

```sh
python -m a7_dataset.drawing_effect_animation --family water --output out/water-loop
python -m a7_dataset.drawing_effect_animation --clip clip.json --output out/effect-loop
```

clip.json, sequence.json, frame-NN/{recipe.json,scene.json,beauty.png,draw.ts} com SHA256, bytes, tempo, dimensões e flags de revisão. Staging limpo em falha, saída existente recusada; requer diretório de destino estável durante publicação. Não há atlas/GIF/ZIP, emissão ou oclusão animada V3, job persistente ou UI nesta etapa. Testes de loop, seed, paridade estática, PNGs, contratos e exportação escritos; não executados integralmente. Sem CI, treino, deploy ou aprovação. Próximo: composição V3 por quadro, exportação sincronizada e homologação visual.

A composição temporal com emissão e oclusão agora possui contrato separado [A7_GRAPHICS_EFFECT_ANIMATION_V1](GRAPHICS_EFFECT_ANIMATION.md). O exportador de efeitos isolados permanece intacto.

A composição animada agora possui [atlas físico sincronizado](GRAPHICS_EFFECT_ATLAS.md), sem duplicar os canais estáticos. Não altera o exportador de efeitos isolados.

[Auditoria temporal](EFFECT_TEMPORAL_REVIEW.md): preflight da topologia e endpoints antes da exportação isolada; métricas de continuidade e cobertura sem aprovação automática.

Os presets de fogo, fumaça, gosma e orbe passaram a usar picos defasados entre controles. Água inalterada; nenhum algoritmo ou receita salva é modificado. [Comparação real dos 120 quadros](EFFECT_TEMPORAL_REVIEW.md#consolidação-temporal-2--presets-realmente-rasterizados).

## Movimento orgânico V2

[A7_DRAWING_EFFECT_ANIMATION_V2](DRAWING_ORGANIC_MOTION.md) adiciona movimento cíclico opcional de fogo e fumaça, com advecção analítica e reciclagem em alpha zero. V1 e presets existentes permanecem iguais. CLI --organic; não altera os endpoints.
