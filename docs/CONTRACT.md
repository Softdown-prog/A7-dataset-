# A7_DATASET_SAMPLE_V1 (experimental)

**Proveniência, atribuição e uso comercial:** consulte [a política do projeto](ATTRIBUTION_AND_COMMERCIAL_USE.md). O contrato técnico não concede licença ou autorização comercial por si só.

Cada linha de manifest.jsonl contém schema, id, family, split, seed, description, recipe, provenance, image e image_sha256. Em recipes-only, os dois campos de imagem são null. A receita contém formula, size (pixels), rx, ry, depth (coordenadas normalizadas), angle (radianos), color (RGB 0..255), light (vetor XYZ unitário), ambient e specular. O fundo é transparente. Eixo X direita, Y baixo, Z em direção à câmera; luz usa a mesma convenção. O render calcula um campo de altura e sua normal por diferenças finitas; a luz difusa e especular são aproximações, sem sombra projetada, textura ou perspectiva 3D.

A descrição contém os parâmetros arredondados e é auxiliar; a receita é o alvo estruturado exato. O gerador não aprende linguagem. seed deriva de SHA-256 da seed global, índice e família; não é uma sequência dependente da ordem de processamento. A família determina split fixo, inclusive entre lotes. Cone/anel são OOD; para futura validação por classe, criar famílias independentes e splits adicionais sem misturar variantes correlacionadas.

A proveniência indica fórmula própria e versão, sem referência externa. O resumo registra versões NumPy/Pillow/Python, contagens e SHA-256 do manifesto. A reprodução byte a byte é esperada no mesmo ambiente fixado; diferenças entre plataformas/versões podem alterar pixels ou compressão. Duplicatas raster exatas e receitas idênticas interrompem o lote. Não prova ausência de duplicatas perceptuais. Lotes são publicados localmente só após conclusão; saída existente é recusada.

O contrato é separado do A7_COMPONENT_REVIEW_FORM_V1. A futura ponte deve traduzir apenas capacidades suportadas, rejeitar perdas semânticas e comparar renderizações antes de promover.

## Supervisão geométrica opcional (v0.2)

Com --maps, a linha ganha o campo maps: mask/depth/normal, cada qual com path relativo e sha256 dos bytes do PNG. batch.json registra maps=true. Sem a opção, não há novos campos por amostra. As receitas, IDs, seeds e splits existentes permanecem iguais; a proveniência registra a versão nova.

- mask: PNG L, 0 no fundo e 255 na superfície.
- depth: PNG grayscale 16 bits, altura analítica dividida por recipe.depth, quantizada em 0..65535; recuperar altura multiplicando depth/65535 por recipe.depth. Use mask para distinguir fundo de altura zero.
- normal: PNG RGBA, RGB = round((XYZ+1)*127.5), alfa igual à máscara; vetor unitário aproximado por diferenças finitas, nos eixos X direita, Y baixo, Z câmera. Fora da máscara todos os canais são zero. Decodificar RGB/127.5 - 1 e renormalizar se necessário.
- Mapas sem perspectiva, sombras projetadas, geometria oculta ou informação semântica de partes. Não confundir altura de superfície com distância métrica da câmera.
- --maps e --recipes-only são incompatíveis. Cada mapa usa a resolução da receita e tem hash próprio. A reprodução do PNG original continua vinculada ao hash e ambiente; mapas não são um novo renderer.


## Perfis de geometria (v0.2.1)

classic (padrão): sequência e receitas originais preservadas; apenas a versão de proveniência muda. extended acrescenta cinco campos de altura, com os mesmos parâmetros da receita: diamond, hexagon, cross (train), scallop (validation), crescent (test). As cinco fórmulas anteriores mantêm seus splits. Lote extended exige pelo menos dez exemplos; a distribuição é cíclica e batch.json inclui profile e families. IDs não incluem perfil, de propósito: uma receita igual continua com o mesmo ID. Pode haver exemplos idênticos entre perfis ou lotes; deduplicar globalmente antes de treinar. A divisão é por fórmula, não prova independência visual de famílias relacionadas. Os splits de teste são desafios fora da distribuição, não classificação supervisionada de rótulos vistos. Não usar imagens/receitas de teste como referências de treino.

Fórmulas novas usam u,v locais normalizados: losango pela norma L1; hexágono por interseção de três pares de semiplanos; cruz por união de duas caixas; scallop por contorno radial de cinco lóbulos; crescente pela diferença entre dois discos. O relevo é analítico, com recortes transparentes reais. Não há sólidos 3D, sombra projetada nem textura neste piloto.

## Materiais opcionais (v0.3)

--materials inclui material versionado dentro da receita e portanto do ID; batch.json inclui contagem por material. Campos e comportamento em [MATERIALS.md](MATERIALS.md). Mapas geométricos não incluem detalhes de textura. Receitas antigas sem material mantêm o renderer original.

## Perfil objects (v0.4)

Receita de composição versionada em vez dos parâmetros de uma única primitiva. O campo parts na receita guarda hierarquia e primitivas; com --maps o conjunto inclui parts (PNG L de IDs visíveis). Ver [COMPOSITION.md](COMPOSITION.md) para semântica de profundidade local, limites e split. Contrato experimental separado do Asset Forge.

## Perfil objects-v2 (v0.4.1)

Receitas de composição V2 acrescentam variant e sockets; os mapas mantêm a semântica V1. Ver [STRUCTURES.md](STRUCTURES.md). Não converter silenciosamente receitas antigas.

## Corpus supervisionado (v0.5.0)

Exportação A7_SUPERVISED_DRAW_V1 / A7_SUPERVISED_CORPUS_V1, separada dos lotes. Ver [SUPERVISED.md](SUPERVISED.md). Não confundir input com metadados nem target com contrato Canvas do Asset Forge.

## Perfil objects-diverse-v1 (V0.5.9)

Receitas de composição V2 e mapas existentes, nova sequência independente por seed e índice. Layout completo ou reduzido por componente opcional; não altera os contratos anteriores. Ver [DIVERSITY.md](DIVERSITY.md).

## Anatomia V0.6.0

Contrato separado A7_ANATOMY_RECIPE_V1 / A7_ANATOMY_BATCH_V1, sem alteração do contrato de objetos. Ver [ANATOMY.md](ANATOMY.md).

A7_ANATOMY_VECTOR_V1 e A7_ANATOMY_MLP_V1: parâmetros de rig normalizados e piloto independente de aparência. Ver [ANATOMY_PILOT.md](ANATOMY_PILOT.md).

## Catálogo local V0.6.3

A7_MANAGED_DATASET_V1 e A7_MANAGED_TRAINING_V1 vinculam resultados dos contratos anteriores sem alterá-los. Ver [MANAGER.md](MANAGER.md).

A7_LOCAL_JOB_V1 registra pedidos, estados, progresso e resultado do catálogo em SQLite local. Ver [JOBS.md](JOBS.md).

API local /api/v1 e painel compartilham contratos existentes, sem aprovar prévias como dados. Ver [PANEL.md](PANEL.md).

A7_ANATOMY_INFERENCE_V1: inferência portátil de rig com hashes explícitos, domínio e abstenção; ver [ANATOMY_INFERENCE.md](ANATOMY_INFERENCE.md).

A7_APPEARANCE_BATCH_V1 / A7_APPEARANCE_SAMPLE_V1: dados de aparência e equipamento local em contratos de autoria do Asset Forge. Ver [APPEARANCE.md](APPEARANCE.md).

A7_APPEARANCE_VECTOR_V1 / A7_APPEARANCE_MLP_V1: saída numérica e categórica restrita, encaixe explícito de rig, ver [APPEARANCE_PILOT.md](APPEARANCE_PILOT.md).

A7_APPEARANCE_INFERENCE_V1: previsão de outfit sobre rig fornecido e hashes de pesos explícitos, ver [APPEARANCE_INFERENCE.md](APPEARANCE_INFERENCE.md).

V0.7.1: camada HTTP Flask/Jinja2 preserva contratos da API v1 e SQLite; ver [PANEL.md](PANEL.md).

A7_DIRECTIONAL_BATCH_V1 / A7_DIRECTIONAL_CHARACTER_V1: quatro projeções autorais agrupadas, render por Asset Forge e separação de famílias; ver [DIRECTIONAL.md](DIRECTIONAL.md).

A7_DIRECTIONAL_PROJECTION_V1: propostas e diagnósticos de quatro projeções ortográficas sobre prior autoral de profundidade; ver [DIRECTIONAL_PROJECTION.md](DIRECTIONAL_PROJECTION.md).

A7_DIRECTIONAL_REVIEW_V1: diagnósticos de composição e revisão local das quatro projeções, sem aprovação; ver [DIRECTIONAL_REVIEW.md](DIRECTIONAL_REVIEW.md).

A7_ASSET_REQUEST_V1 / A7_ASSET_REQUEST_RESULT_V1: pedido explícito de render original público e recibo de artefatos, ver [ASSET_REQUESTS.md](ASSET_REQUESTS.md).

A7_ORGANIC_RECIPE_V1 / A7_ORGANIC_BATCH_V1 / A7_ORGANIC_SAMPLE_V1: superfícies orgânicas e mapas de materiais, independentes dos contratos históricos; ver [ORGANIC.md](ORGANIC.md).

A7_ORGANIC_WOOD_RECIPE_V1 / A7_ORGANIC_WOOD_BATCH_V1 / A7_ORGANIC_WOOD_SAMPLE_V1: perfil wood-v1 separado, [contrato](ORGANIC_WOOD.md).

A7_ORGANIC_FOLIAGE_RECIPE_V1 / A7_ORGANIC_FOLIAGE_BATCH_V1 / A7_ORGANIC_FOLIAGE_SAMPLE_V1: perfil foliage-v1, hierarquia determinística, mapas de partes e materiais, [contrato](ORGANIC_FOLIAGE.md).

A7_ORGANIC_ROCK_RECIPE_V1 / A7_ORGANIC_ROCK_BATCH_V1 / A7_ORGANIC_ROCK_SAMPLE_V1: rock-v1, mapa blend L de mistura contínua, [contrato](ORGANIC_ROCK.md).

A7_ORGANIC_SUPERVISION_V1 / A7_ORGANIC_SUPERVISION_SAMPLE_V1: exportação por split, recibos e mapas individuais de quatro perfis; [contrato](ORGANIC_EXPORT.md).

A7_ORGANIC_IN_DOMAIN_V1 / A7_ORGANIC_IN_DOMAIN_SAMPLE_V1: protocolo seed_group_in_domain separado dos splits OOD, [contrato](ORGANIC_IN_DOMAIN.md).

A7_ORGANIC_WOOD_RECIPE_V2 / A7_ORGANIC_WOOD_BATCH_V2 / A7_ORGANIC_WOOD_SAMPLE_V2; A7_ORGANIC_FOLIAGE_RECIPE_V2 / A7_ORGANIC_FOLIAGE_BATCH_V2 / A7_ORGANIC_FOLIAGE_SAMPLE_V2: candidatos de refinamento separados. A7_GEOMETRY_QUALITY_REVIEW_V1: revisão train-only, [contrato](QUALITY_REVIEW.md).

A7_PRIMITIVE_FINISH_RECIPE_V1 / A7_PRIMITIVE_FINISH_REVIEW_V1: acabamento candidato e revisão pareada train-only, [contrato](PRIMITIVE_FINISH.md).

A7_OBJECT_FINISH_RECIPE_V1 / A7_OBJECT_FINISH_REVIEW_V1: acabamento de objetos train-only, [contrato](OBJECT_FINISH.md).

A7_OBJECT_STRUCTURE_RECIPE_V1 / A7_OBJECT_STRUCTURE_REVIEW_V1: candidatos estruturais tree/house train-only, mapas próprios, [contrato](OBJECT_STRUCTURE_REVIEW.md).

A7_ANATOMY_FINISH_RECIPE_V1 / A7_ANATOMY_FINISH_REVIEW_V1: candidato frontal train-only, topologia preservada, [contrato](ANATOMY_FINISH_REVIEW.md).

A7_ROCK_FINISH_RECIPE_V1 / A7_ROCK_FINISH_REVIEW_V1: refinamento de rochas train-only, [contrato](ROCK_FINISH_REVIEW.md).

A7_EDGE_COVERAGE_RECIPE_V1 / A7_EDGE_COVERAGE_REVIEW_V1: cobertura visual separada da supervisão nativa, [contrato](EDGE_COVERAGE_REVIEW.md).

A7_GEOMETRY_FIRST_CORPUS_V1 / A7_GEOMETRY_FIRST_SAMPLE_V1 / A7_GEOMETRY_PROGRAM_V1: comandos geométricos sem RGB, [contrato](GEOMETRY_FIRST.md).

A7_FOUNDATION_CORPUS_V1 / A7_FOUNDATION_SAMPLE_V1 / A7_CANVAS_GEOMETRY_V1: fundamentos geométricos normalizados, [contrato](GEOMETRY_CURRICULUM.md).

A7_DEV_WORKER_PLAN_V1 / A7_DEV_WORKER_RECEIPT_V1 / A7_DEV_WORKER_RUN_V1: execução explícita de tarefas tipadas com recibos, [contrato](../workers/README.md).

A7_TRANSFORM_CORPUS_V1 / A7_TRANSFORM_SAMPLE_V1: relações afins e subdivisão de Bézier, [contrato](GEOMETRY_TRANSFORMS.md).

A7_RELATION_CORPUS_V1 / A7_RELATION_SAMPLE_V1: interseções e regiões de retângulos, [contrato](GEOMETRY_RELATIONS.md).

A7_VOLUME_CORPUS_V1 / A7_VOLUME_SAMPLE_V1 / A7_CONVEX_SOLID_PROJECTION_V1: sólidos convexos e projeção ortográfica, [contrato](GEOMETRY_VOLUME.md).

A7_ASSEMBLY_CORPUS_V1 / A7_ASSEMBLY_SAMPLE_V1 / A7_SEMANTIC_ASSEMBLY_V1: composição de partes e contatos, [contrato](GEOMETRY_ASSEMBLIES.md).

A7_ARTICULATION_CORPUS_V1 / A7_ARTICULATION_SAMPLE_V1 / A7_PLANAR_ARTICULATION_V1: cinemática direta planar e comprimentos preservados, [contrato](GEOMETRY_ARTICULATION.md).

A7_ANATOMICAL_CONTOUR_CORPUS_V1 / A7_ANATOMICAL_CONTOUR_SAMPLE_V1 / A7_ARTICULATED_CONTOURS_V1: tubos e juntas Bézier articulados, [contrato](GEOMETRY_CONTOURS.md).

A7_VEGETATION_CORPUS_V1 / A7_VEGETATION_SAMPLE_V1 / A7_PLANT_HIERARCHY_V1: vegetação planar hierárquica e contornos fechados, [contrato](GEOMETRY_VEGETATION.md).

A7_RELIEF_CORPUS_V1 / A7_RELIEF_SAMPLE_V1 / A7_HEIGHT_SURFACE_V1: superfícies de altura 2.5D e segmentos de nível, [contrato](GEOMETRY_RELIEF.md).

A7_COMPOSITION_CORPUS_V1 / A7_COMPOSITION_SAMPLE_V1 / A7_CONSTRAINED_SCENE_V1: composição planar com contatos, contenção, simetria e zonas livres, [contrato](GEOMETRY_COMPOSITION.md).

A7_UNION_CONTOUR_CORPUS_V1 / A7_UNION_CONTOUR_SAMPLE_V1 / A7_ORTHOGONAL_UNION_V1: anéis de união ortogonal e cavidades, [contrato](GEOMETRY_UNION_CONTOURS.md).

A7_OFFSET_CORPUS_V1 / A7_OFFSET_SAMPLE_V1 / A7_ORTHOGONAL_OFFSET_V1: expansão e erosão ortogonal regularizadas, [contrato](GEOMETRY_OFFSETS.md).

A7_BEZIER_CONTACT_CORPUS_V1 / A7_BEZIER_CONTACT_SAMPLE_V1 / A7_BEZIER_GRAPH_CONTACT_V1: contatos racionais exatos de gráficos Bézier, [contrato](GEOMETRY_BEZIER_CONTACTS.md).

A7_CURVED_CUTOUT_CORPUS_V1 / A7_CURVED_CUTOUT_SAMPLE_V1 / A7_CURVED_CUTOUT_REGION_V1: diferença delimitada com lentes Bézier e área racional, [contrato](GEOMETRY_CURVED_CUTOUTS.md).

A7_SMOOTH_CONTOUR_CORPUS_V1 / A7_SMOOTH_CONTOUR_SAMPLE_V1 / A7_SELECTIVE_QUADRATIC_SMOOTHING_V1: suavização seletiva G1 de polígonos simples, [contrato](GEOMETRY_SMOOTHING.md).

A7_FANTASY_BOW_CORPUS_V1 / A7_FANTASY_BOW_SAMPLE_V1 / A7_FANTASY_BOW_ICON_V1: fita cúbica espelhada e âncoras decorativas, [contrato](GEOMETRY_FANTASY_BOWS.md).

A7_SHARD_PLAN_V1 / A7_SHARD_RECEIPT_V1 / A7_SHARD_AUDIT_V1: [contrato de geração retomável](GEOMETRY_SHARDS.md). A7_INVENTORY_ICON_CORPUS_V1 / A7_INVENTORY_ICON_SAMPLE_V1 / A7_INVENTORY_PICTOGRAM_V1: pictogramas de inventário.

A7_RECIPE_CATALOG_V1 e A7_FANTASY_STAFF_CORPUS_V1 / A7_FANTASY_STAFF_SAMPLE_V1 / A7_FANTASY_STAFF_ICON_V1: [contrato](GEOMETRY_CATALOG.md).

A7_FANTASY_STAFF_REFINEMENT_V2 / A7_STAFF_REFINEMENT_SAMPLE_V2 / A7_STAFF_REFINEMENT_COMPARISON_V1: candidato opcional do lote 018, não altera V1 nem constitui corpus aprovado. Ver GEOMETRY_CATALOG.md.

A7_ORGANIC_BRANCH_REFINEMENT_V2 / A7_ORGANIC_BRANCH_SAMPLE_V2 / A7_ORGANIC_BRANCH_COMPARISON_V1: [candidatos de refinamento orgânico dos lotes 007 e 008](GEOMETRY_ORGANIC_REFINEMENT.md), sem substituir os contratos V1.

A7_ORGANIC_DETAIL_REFINEMENT_V3 / A7_ORGANIC_DETAIL_SAMPLE_V3 / A7_ORGANIC_DETAIL_COMPARISON_V1: [detalhes orgânicos opcionais](GEOMETRY_ORGANIC_REFINEMENT.md), sem substituir V1/V2 ou aprovar corpus.

A7_ORGANIC_SILHOUETTE_REFINEMENT_V4 / A7_ORGANIC_SILHOUETTE_SAMPLE_V4 / A7_ORGANIC_SILHOUETTE_COMPARISON_V1: [candidatos V4 e prévias](GEOMETRY_ORGANIC_REFINEMENT.md), sem promoção ou substituição de V1–V3.
