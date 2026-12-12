# A7_RENDER_PASSES_V1 — primeira implementação opt-in

Backend analytic-height-v1 (primitivas e objetos do contrato A7_DRAW_COMMANDS_V1). Não altera o renderer padrão, mapas de supervisão, lotes ou pesos. CPU com NumPy/Pillow existentes. Ainda sem homologação de execução.

Python: `from a7_dataset.render_passes import build; manifest, pngs = build(recipe)`. PNGs em memória, sem persistência. API Flask autenticada POST /api/v1/render-passes-preview, corpo {"recipe": ...}; devolve manifesto, receita e imagens PNG base64 indexadas por canal. Disponibilidade em GET /api/v1/capabilities → render_passes. Limites herdados: 32–256 primitivas, 64–256 objetos. UI e ZIP ficam para MAP-08.

| Canal | Formato | Semântica |
| --- | --- | --- |
| beauty | RGBA8 sRGB | render legado, objetivo de paridade byte a byte |
| albedo | RGBA8 sRGB | pigmento e textura procedural antes de luz |
| normal | RGBA8 linear | X direita, Y baixo, Z câmera; RGB=(n+1)/2 |
| height | L16 linear | altura local, intervalo 0..recipe.depth |
| emissive | RGBA8 sRGB | RGB zero: receitas suportadas não têm emissão; alpha de cobertura |
| coverage | L8 | 0/255 |
| part_ids | L8 | 0 fundo; códigos de partes na ordem da receita |
| material_ids | L8 | 0 fundo; códigos por nome em ordem lexicográfica, legenda explícita |
| camera_depth | indisponível | não existe no motor de altura |

Máscaras por material/parte podem ser derivadas por igualdade de IDs, sem interpolação. Códigos de partes são estáveis na mesma ordem de receita, não um registro global. Materiais sem nome são unassigned. A propriedade de pixel é resolvida pelo painter order do motor existente, não por altura máxima. O manifesto registra o mesmo recorte, origem superior esquerda, direção frontal estática, frame zero, pivô não declarado (null), tamanho, versões, hash da receita e hash dos PNGs. Não interpreta altura como Z de câmera. Sem transparência parcial, oclusão de geometria escondida, luz dinâmica, emissão não nula ou suporte a cenas Skia/volumétricas neste backend.

Próxima etapa: capturar atributos no z-buffer volumétrico (normal final, albedo, emissão não nula, profundidade com intervalo compartilhado), depois integrar superfícies vetoriais e UI. Critérios e testes de paridade adicionados; não declarar aprovação antes da execução.

## Backend volumétrico estático (volume-zbuffer-v1)

Nova entrada opt-in: `a7_dataset.volume_engine.volume_render_passes.build(recipe, direction, size, depth_range=None, mask_spec=None)`. API autenticada POST /api/v1/volume-render-passes-preview, campos recipe (A7_VOLUMETRIC_V1), direction (south/east/north/west), size (32..1024), opcionais depth_range e mask_spec (A7_VOLUME_MASK_SPEC_V1). Capacidade anunciada em volume_render_passes. Não altera o contrato do endpoint analítico.

- Beauty e passes capturados na mesma decisão do z-buffer, resolução nativa 1x, sem interpolação de IDs. Maior profundidade projetada ganha; empate preserva a primeira face, como no renderer anterior.
- Albedo usa pigmento saturado, modulação procedural e musgo antes da luz; normal de iluminação final inclui relevo e suavização existente, projetada X direita/Y baixo/Z câmera. Emissive exporta a cor intrínseca da emissão com multiplicador linear do material, codificada sRGB. O beauty legado usa aritmética artística sRGB; o emissive exportado não é uma decomposição radiométrica exata desse beauty e não implica bloom.
- Camera depth PNG16 representa projeção relativa ao alvo ortográfico, em unidades do modelo, maior = mais próximo. Recuperar Z = lo + (hi-lo)*pixel/65535. Intervalo padrão simétrico pela esfera que contém a malha em torno do alvo, compartilhado entre as quatro vistas estáticas. Intervalo explícito deve conter toda a geometria projetada nas quatro vistas; rejeição em vez de clipping intencional. Não normalizar por frame. Height indisponível neste backend.
- Part IDs e material IDs são PNG16 (até 256 partes, 0 fundo); legenda estável na ordem da receita e por nomes de materiais usados. Grupos opcionais fornecem conjuntos de IDs para máscaras semânticas visíveis. Cobertura binária separada. Não exporta partes ocultas, superfícies translúcidas ou mapas de animações nesta etapa.
- Testes de paridade, invariância à luz, emissivos, normais, grupos e faixa compartilhada escritos, ainda não executados. Sem homologação visual, benchmark, UI ou ZIP; integração Skia e clips animados pendentes.

## Passes de animação volumétrica (A7_VOLUME_ANIMATION_PASSES_V1)

Usa o rig e o clip A7_VOLUME_CLIP_V1 existentes, incluindo IK, contatos e deslocamentos produzidos por clip_frames. Não altera animações existentes. Duas travessias da timeline: primeira calcula esfera conservadora de todos os vértices posados em todos os quadros exportados, ou valida intervalo explícito contra as quatro vistas; segunda renderiza os frames. O intervalo não é ajustado por frame. Não promete conter poses intermediárias não amostradas ou outros clips. Para compartilhar entre clips, declarar e validar o mesmo intervalo.

API autenticada POST /api/v1/volume-animation-passes-preview: recipe, clip, direction, frame (índice zero), size opcional (96 padrão), depth_range e mask_spec opcionais. Retorna somente um frame/direção com todos os canais, manifesto e hash do clip. O frame é amostrado pela mesma timeline do exportador. O pivô continua null se não declarado; origem/câmera e recorte integral são fixos, sem recentrar por frame.

CLI: `python -m a7_dataset.volume_engine.volume_animation_passes --recipe recipe.json --clip walk.json --output out/walk-passes --size 96`. Opcional --depth-range LO HI, --mask-spec spec.json. Um clip por comando, 4–32 frames, quatro direções, 32–1024 px nativos. Exporta inputs, animation_passes.json e subdiretórios direction/NN com manifestos e oito PNGs por frame. Grupos de máscara são conjuntos de IDs, não PNGs separados. A posição atlas_rect usa colunas por frame e linhas south/east/north/west; atlas_size descreve a montagem, não gera atlas físico nesta etapa. PNGs são escritos por frame, sem reter todos os rasters ou poses na RAM. Diretório temporário irmão e publicação só após sucesso; saída existente recusada.

Escopo opaco, sem supersampling, sem UI/ZIP ou aprovação automática. Testes de paridade por frame, hashes, cobertura, intervalos e rejeição escritos, não executados.

## Backend vetorial Skia

[A7_GRAPHICS_SURFACES_V1](GRAPHICS_SURFACES.md): metadados explícitos de pigmento, altura planar, emissão e grupos de camadas; exportação A7_RENDER_PASSES_V1 com cobertura antialias e IDs discretos. Camera_depth ausente por não haver projeção volumétrica. API de prévia e exemplo originais. Sem homologação, relevo curvo, UI ou ZIP nesta etapa.

## Atlas físico por canal

[A7_VOLUME_PASS_ATLAS_V1](VOLUME_PASS_ATLAS.md) monta as sequências volumétricas existentes em páginas sincronizadas, preservando formatos PNG8/16 e coordenadas de todos os quadros. CLI independente sem rerender. ZIP animado e homologação pendentes.

## Exportação ZIP animada

[A7_VOLUME_ANIMATION_BUNDLE_V1](VOLUME_ANIMATION_BUNDLE.md): ZIP local verificável dos atlas, receitas, rig e clip, mantendo os PNGs originais e sem duplicar frames. UI e homologação pendentes.
