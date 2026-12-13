# Mapas de renderização e máscaras — backlog de Graphics Core

Status: implementação inicial opt-in no motor de altura, ainda não homologada. Solicitação do proprietário em 12/12/2026. Esta melhoria é transversal ao motor de autoria, não uma nova família de assets ou um treinador. Registrar agora, preservar a frente atual e inserir a fundação de superfícies antes de consolidar os materiais avançados. Escopo: Dataset Forge, Python CPU e painel Flask; não editar Terrania ou Asset Forge nesta tarefa.

## Viabilidade verificada no código

- `a7_dataset/render.py` e `materials.py`: albedo de primitivas antes da luz difusa/especular; separar exportação sem mudar o PNG legado. Para objetos compostos, reaproveitar a seleção de superfície da composição.
- `a7_dataset/maps.py`: normal XYZ em RGBA8, altura normalizada pela profundidade declarada em PNG16, máscara e IDs de partes. Altura analítica não equivale a distância de câmera.
- `volume_engine/volumetric.py`: rasterização opaca com z-buffer (maior Z projetado = mais próximo), normais de faces e interpoladas, IDs opcionais. Exportar os atributos da mesma superfície vencedora no mesmo passe; não confundir normal de sombra com normal final de material.
- `volume_engine/volume_materials.py`: cor base, modulação procedural, musgo, relevo e emissão escalar presentes; separar albedo, normal perturbada e emissão antes de somar luz. A fórmula legada não deve ser alterada silenciosamente.
- `volume_engine/volume_masks.py`: part_ids, grupos por material, slots, regiões e equipmentSlots, resolvidos pela profundidade; partições visíveis, não sprites completos de peças ocultas.
- `graphics_core/render.py`: compõe camadas e gradientes via Skia/Pillow. Atualmente entrega a imagem RGBA, não possui descrição suficiente de superfícies para normais, profundidade ou albedo inequívoco. Gradientes pintados podem já conter luz; não inferir albedo ou profundidade real pelo RGB.

Conclusão: viável na arquitetura, com contrato novo e opt-in, sem exigir GPU para geração. Desempenho e paridade ainda não medidos. Efeitos dinâmicos exigem shaders no consumidor; exportar mapas não implementa esses efeitos.

## Tarefas de implementação (pendentes)

- [ ] MAP-01 — Definir contrato experimental proposto A7_RENDER_PASSES_V1. Manifesto com identidade da receita, revisão, versão/backend, direção, frame, resolução, origem/pivô, caixa de recorte compartilhada, espaço de cor, espaço/eixos da normal, escala/unidade e intervalo de profundidade, semântica alfa, hashes e disponibilidade de cada canal. Diferenciar height, camera_depth e dados ausentes; não preencher ausências com dados inventados. Preservar todos os contratos V1 existentes.
- [ ] MAP-02 — Albedo RGBA8 sRGB: pigmento, textura e variações intrínsecas sem luz, sombra, especular ou emissão. Para o vetor, declarar pigmento separado de efeitos de pintura; cenas antigas com luz pintada não ganham albedo automaticamente. Reutilizar cálculo de material, sem duplicar fórmulas.
- [ ] MAP-03 — Normal RGBA8 linear: vetor unitário codificado RGB=(n+1)/2, alpha de cobertura; convenção interna projetada X direita/Y baixo/Z câmera e conversão explícita para consumidores Y+. Obter da geometria, derivadas do height field ou relevo declarado; documentar se geométrica ou perturbada. Não deduzir normais de brilho da imagem. Renormalizar ao redimensionar; tratar bordas pela cobertura.
- [ ] MAP-04 — Depth PNG16 linear: profundidade de câmera com intervalo fixado por asset/clip e unidades recuperáveis; preservar mapa height legado separadamente. Fundo identificado por máscara; zero pode ser válido em primeiro plano. Nunca normalizar quadro a quadro. Para vetores 2D, requer Z/relevo explícito; ordem de pintura sozinha não é profundidade métrica.
- [ ] MAP-05 — Emissive RGB(A)8 sRGB com intensidade linear declarada e extensão futura HDR se necessária. Preto para materiais não emissores, cobertura separada de brilho. Exportar emissão de runas, olhos, fogo, magia, cristais; não classificar metal refletivo como emissivo. Bloom/aura e luz sobre o cenário são efeitos independentes, opcionais e externos ao mapa.
- [ ] MAP-06 — Máscaras L8/IDs sem perdas: materiais, regiões anatômicas, roupas, equipamentos e emissivos. IDs estáveis e legenda no manifesto; máscaras visíveis respeitam oclusão e não inventam partes escondidas. Grupos de famílias distintas podem sobrepor; dentro de uma partição opaca, pixels pertencem a um ID. Definir explicitamente política para camadas translúcidas; IDs discretos sem interpolação de cores; cobertura antialias separada. Exportação opcional de peças isoladas requer outro contrato.
- [ ] MAP-07 — Integrar passes ao rasterizador geométrico e volumétrico de modo opt-in, com buffers compartilhados, captura da superfície vencedora e regressão byte a byte do beauty legado. Depois integrar ao Graphics Core por campos de superfície declarados (material_id, pigmento, relevo/Z, emissão e grupos; nomes definitivos a decidir). Não obrigar Skia a simular um motor 3D. Começar com superfícies opacas, tratar transparência real/refração em etapa própria.
- [ ] MAP-08 — Flask: seletor de mapas, comparação e luz interativa de diagnóstico calculada em Python; exportação por canais e pacote ZIP com manifesto. Mesma pose, câmera, resolução, pivô, padding e atlas/frame para todos os mapas. Evitar JSON base64 de todos os mapas em lotes grandes; geração opcional/por frame e exportação em fluxo. Não expor operações sem autenticação.
- [ ] MAP-09 — Validação: esfera/placa (normais conhecidas), dois sólidos oclusos (Z/IDs coerentes), troca de luz (albedo/emissão invariantes), superfície não emissiva (zero), cristal com runa, roupa com máscara de tecido, criatura animada em quatro direções. Conferir dimensões, alpha, hashes, reconstrução de valores, eixos, intervalos fixos, mapas sem halos, IDs estáveis, regressão legacy. Medir CPU, RAM, latência e tamanho a 96/256/512/1024 px; não aprovar arte automaticamente.
- [ ] MAP-10 — Documentar consumo em jogos: Phaser 3 Light2D/WebGL com normal map e textura sem iluminação baked; depth/emissão/máscaras precisam de pipelines/shaders específicos quando aplicável, com fallback beauty para dispositivos sem suporte. Apenas contrato de consumo aqui; não alterar runtime de outro repositório. Dataset: associação receita/mapas por hashes, splits preservados, exportação supervisionada somente após revisão explícita.

## Ordem e critérios

1. Especificação MAP-01 e prova de alinhamento no motor já existente.
2. Albedo, normal, depth e emissive + IDs no mesmo raster (MAP-02 a 07).
3. Integração progressiva no vetor, painel/exportação e validação (MAP-08/09).
4. Homologação artística, documentação e consumo (MAP-10), antes de ampliar corpus.

Uma imagem de 1024² requer aproximadamente 4 MiB por RGBA8, 2 MiB por depth16 e 1 MiB por máscara L8 descomprimida; três RGBA8 de albedo, normal, emissive, mais beauty, depth e uma máscara totalizam cerca de 19 MiB apenas em buffers finais. Intermediários, IDs, supersampling, listas Python, múltiplos quadros e ZIP elevam o pico. Não é benchmark. CPU/RAM da VPS devem ser medidos antes de escolher concorrência e armazenamento. Não impor novo limite de treino nem promover outputs automaticamente.

## Referências técnicas externas

- Khronos glTF 2.0, materiais, normal e emissão: https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html (referência de semântica e espaços de cor, não adoção obrigatória de glTF).
- Godot CanvasTexture: https://docs.godotengine.org/en/stable/classes/class_canvastexture.html (iluminação 2D e convenção de normal).
- Phaser 3 LightPipeline: https://phaser.io/oss/docs/api-documentation/3.90.0/class/renderer-webgl-pipelines-lightpipeline (consumo de normal map por iluminação WebGL).

## Implementação inicial

[Contrato e adaptador de altura V1](RENDER_PASSES_V1.md): MAP-01 definido inicialmente, MAP-02/03 e MAP-06 parcialmente implementados para primitivas/objetos legados; MAP-05 apenas emissão zero real do legado; MAP-04 camera_depth explicitamente indisponível. MAP-07 parcial e MAP-09 com testes escritos, não executados. UI, ZIP, volume, vetores e emissão não nula pendentes. Manter caixas do backlog abertas até homologação completa.

## Adaptador volumétrico estático

MAP-02/03/04/05/06/07: implementação inicial do backend volume-zbuffer-v1 com albedo, normal final, emissão não nula, profundidade de câmera PNG16 e IDs/grupos visíveis no mesmo passe de oclusão. Escopo estático opaco, sem supersampling e sem clips. MAP-09: testes escritos, não executados. [Contrato atualizado](RENDER_PASSES_V1.md). Integração vetorial, UI, ZIP e homologação continuam abertas.

## Passes animados

MAP-04/06/07: adaptação inicial para clips volumétricos com intervalo compartilhado entre quadros/direções e IDs de partes constantes. CLI por sequência de PNGs e API de prévia individual; atlas físico, UI, ZIP, transparência e homologação ainda pendentes. Testes escritos, não executados. [Contrato](RENDER_PASSES_V1.md).

## Superfícies vetoriais

MAP-02/03/05/06/07: implementação inicial opt-in do Graphics Core, com declaração obrigatória de pigmento, plano de altura, emissão e grupos, preservando a cena V1. Normal e height derivados da declaração, camera_depth indisponível. MAP-09 testes escritos, não executados. [Semântica e limites](GRAPHICS_SURFACES.md). Curvatura, encaixe com superfície, UI e exportação ZIP pendentes.

## Relevo vetorial V2

MAP-03/07: modelos analíticos de domo, dobra orientada e ondulação radial, componíveis com planos, normais por derivada e faixa de altura conservadora. Exemplo original de túnica. MAP-09: testes escritos, não executados. [Contrato V2](GRAPHICS_SURFACES.md). Texturas de pigmento, transformações, UI, iluminação e exportação ainda pendentes.

## Pigmentos procedurais V3

MAP-02/07: sete famílias de textura original, parametrizadas por seed, escala, orientação, intensidade e pigmentos. Filtragem aproximada declarada no manifesto; preserva os demais passes. MAP-09: testes escritos, não executados. [Contrato](GRAPHICS_SURFACES.md). Próximo: iluminação diagnóstica com albedo/normal/emission e depois transformação de superfícies, UI e ZIP.

## Iluminação diagnóstica

MAP-08 parcial: endpoint de prévia relit independente com albedo/normal/height/emissive/material IDs, luz direcional/pontual, rugosidade e metalicidade por material. MAP-09: testes escritos, não executados. [Contrato](GRAPHICS_LIGHTING.md). UI, ZIP, atlas e validação pendentes; não é PBR físico.

## Inspetor Flask

MAP-08 parcial: seção de edição de receitas e controles de luz/material, comparação de dois canais e downloads PNG/JSON; endpoint de inspeção retorna todos os passes e lit em uma chamada. MAP-09: testes de contrato e template escritos, sem execução. ZIP, atlas, outros backends na UI e homologação pendentes.

## Exportação ZIP estática

MAP-08 parcial: pacote verificável A7_GRAPHICS_REVIEW_BUNDLE_V1 para superfícies Skia V1/V2/V3 e iluminação V1; preserva bytes, receitas, manifestos e hashes da prévia. MAP-09: testes escritos, não executados. [Contrato](GRAPHICS_BUNDLE.md). Atlas físico animado, exportação dos demais backends e homologação pendentes.

## Atlas volumétrico

MAP-08 parcial: atlas físico paginado por canal, verificação de hashes dos frames e cópia sem redimensionamento, com PNG16 nativo. MAP-09: testes escritos, não executados. [Contrato](VOLUME_PASS_ATLAS.md). ZIP animado, interface, transformação de superfícies vetoriais e homologação pendentes.

## ZIP de animações

MAP-08 parcial: CLI de pacote e verificador em fluxo, reutiliza atlas, preserva PNG16 e entradas, registra hashes, não aprova arte. MAP-09: testes escritos, não executados. [Contrato](VOLUME_ANIMATION_BUNDLE.md). UI de animações, integração vetorial e homologação pendentes.

## Consolidação 1 — revisão de integração

Verificação ZIP independente repete inventário semântico do exportador, incluindo posicionamento e unicidade de quadros e coerência com inputs. Captura volumétrica reutiliza atributos de superfície calculados para beauty, evitando amostragem duplicada. Regressões adicionadas; paridade completa, benchmarks e execução dos backends reais ainda pendentes.

## Consolidação 2

[Relatório de revisão isolada](GRAPHICS_CONSOLIDATION.md): preservação exata de RGBA em 105 casos de textura, otimização de detalhe zero e verificações sintéticas de iluminação/formatos nativos. MAP-09 permanece aberto até homologação integral com dependências pinadas.

## Consolidação 3

Validação compartilhada de integridade dos passes vetoriais: formatos nativos, alpha, bbox, normais, altura, IDs e grupos, além dos hashes. MAP-09 continua aberto para render real, benchmarks e homologação integral.
