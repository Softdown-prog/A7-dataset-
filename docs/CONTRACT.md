# A7_DATASET_SAMPLE_V1 (experimental)

Cada linha de manifest.jsonl contém schema, id, family, split, seed, description, recipe, provenance, image e image_sha256. Em recipes-only, os dois campos de imagem são null. A receita contém formula, size (pixels), rx, ry, depth (coordenadas normalizadas), angle (radianos), color (RGB 0..255), light (vetor XYZ unitário), ambient e specular. O fundo é transparente. Eixo X direita, Y baixo, Z em direção à câmera; luz usa a mesma convenção. O render calcula um campo de altura e sua normal por diferenças finitas; a luz difusa e especular são aproximações, sem sombra projetada, textura ou perspectiva 3D.

A descrição contém os parâmetros arredondados e é auxiliar; a receita é o alvo estruturado exato. O gerador não aprende linguagem. seed deriva de SHA-256 da seed global, índice e família; não é uma sequência dependente da ordem de processamento. A família determina split fixo, inclusive entre lotes. Cone/anel são OOD; para futura validação por classe, criar famílias independentes e splits adicionais sem misturar variantes correlacionadas.

A proveniência indica fórmula própria e versão, sem referência externa. O resumo registra versões NumPy/Pillow/Python, contagens e SHA-256 do manifesto. A reprodução byte a byte é esperada no mesmo ambiente fixado; diferenças entre plataformas/versões podem alterar pixels ou compressão. Duplicatas raster exatas e receitas idênticas interrompem o lote. Não prova ausência de duplicatas perceptuais. Lotes são publicados localmente só após conclusão; saída existente é recusada.

O contrato é separado do A7_COMPONENT_REVIEW_FORM_V1. A futura ponte deve traduzir apenas capacidades suportadas, rejeitar perdas semânticas e comparar renderizações antes de promover.
