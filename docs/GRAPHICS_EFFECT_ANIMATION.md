# A7_GRAPHICS_EFFECT_ANIMATION_V1

Composição animada da base vetorial estática com um clip A7_DRAWING_EFFECT_ANIMATION_V1. Reutiliza os operadores temporais e composição V3, sem duplicar renderizadores. Campos: schema, base (Graphics Surfaces ou Lighting), effect (clip), placement, emission e part_placement (mesmas regras V2/V3). Valida todas as cenas amostradas e identidade das camadas antes de renderizar. Dimensões iguais, 32..512 px quadrados; 4..32 quadros. A base e a ordem por parte são estáticas; o efeito varia em tempo normalizado. Intensidade efetiva do proxy acompanha a opacidade da camada animada, conforme V2; cor, força declarada e posição do proxy permanecem fixas. Não simula bloqueio da luz.

Prepared conserva base, mapas nativos e recibo dentro de uma execução; uma única rasterização lógica da base para a sequência, sem cache global. Cada quadro recalcula efeito, emissão, iluminação adicional e oclusão via V3. A prévia individual não reutiliza cache entre requests. Mantém os dez canais V3, sem fabricar normal ou profundidade do efeito. GET /api/v1/graphics-effect-animation-example; POST /api/v1/graphics-effect-animation-preview com {clip,frame}; capabilities.graphics_effect_animation. 

CLI:
```sh
python -m a7_dataset.graphics_core.effect_animation --family fire --output out/fire-composite
python -m a7_dataset.graphics_core.effect_animation --clip clip.json --output out/custom-composite
```

Exporta clip.json, sequence.json, base_maps/ (oito passes nativos da base e recibos), shared/ (base.png e occluder_coverage.png invariantes), frame-NN/ (oito canais variáveis, request V3 completo e manifesto). sequence.json aponta explicitamente para todos os caminhos e hashes; não assumir que cada PNG está dentro do diretório do quadro. Um quadro em memória por vez, sem resize. Flags de revisão falsas; staging limpo em falha, saída existente recusada, diretório de destino deve ficar estável durante publicação. Não gera atlas, GIF ou ZIP nesta etapa. Não anima a base, rig, posição da fonte de luz ou refração. Testes escritos para paridade V3, invariantes, reutilização, hashes e rejeição; execução integral pendente. Sem CI, treinamento, deploy ou promoção. Próximo: atlas paginado por canal e prévia visual.

## Atlas sincronizado

[A7_GRAPHICS_EFFECT_ATLAS_V1](GRAPHICS_EFFECT_ATLAS.md) empacota os oito canais variáveis em páginas sincronizadas sem rerender, preserva os dois canais estáticos e os passes nativos da base. CLI independente; revisão visual pendente.
