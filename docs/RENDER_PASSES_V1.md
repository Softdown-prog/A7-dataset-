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
