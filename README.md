# A7 Dataset Forge

> **Autoria e utilização:** criação e desenvolvimento original por Softdown. O uso de material protegido que dependa de autorização da Softdown exige crédito ao criador; a exploração comercial que dependa dessa autorização requer acordo prévio por escrito, com participação nos lucros ou remuneração expressamente acordada. Consulte a [política de atribuição e uso comercial](docs/ATTRIBUTION_AND_COMMERCIAL_USE.md). As licenças existentes, os direitos de terceiros e as exceções legais permanecem respeitados.

[Graphics Core experimental (Python/Skia CPU)](docs/GRAPHICS_CORE.md): caminhos vetoriais, gradientes e composição de cenas no painel Flask, sem modificar os renderizadores anteriores.

Gerador independente de dados sintéticos originais para o A7 Asset Forge 2D. O objetivo é ensinar autoria procedural de assets de jogos com geometria, profundidade, materiais e, posteriormente, composição e animação. Não é um gerador SVG nem um treinador neural.

[Dataset de decisões geométricas de cajados](docs/STAFF_EDIT_DATASET.md): perguntas e edições geradas automaticamente em blocos, sem PNG.

## Piloto v0.7.6

- Python 3.11+, NumPy e Pillow, CPU, sem APIs de IA ou datasets externos.
- Cinco famílias de superfícies 2D com relevo analítico, normais e iluminação: domo elipsoidal, cápsula, placa chanfrada, cone e anel.
- Cada registro JSONL contém pedido textual, parâmetros estruturados completos, semente, família, split, origem e SHA-256 do PNG RGBA.
- Geração em fluxo, sem carregar todas as imagens em memória; falha em duplicatas e não sobrescreve lotes.
- Treino: domo, cápsula, placa; validação: cone; teste: anel. São desafios de família inédita (OOD), não uma medida de generalização dentro de cada categoria.

```sh
python -m pip install -r requirements.txt
python -m a7_dataset generate --count 100 --seed 729 --size 96 --output out/pilot
python -m unittest discover -s tests -v
```

Para exportar supervisão geométrica por pixel (máscara binária, profundidade de 16 bits e normais XYZ em RGBA), use:
```sh
python -m a7_dataset generate --count 100 --seed 729 --size 96 --maps --output out/maps
```
Para incluir cinco novas famílias (losango, hexágono, cruz, contorno lobado e crescente), totalizando dez:
```sh
python -m a7_dataset generate --profile extended --count 5000 --seed 729 --size 96 --maps --output out/extended
```
O perfil padrão classic conserva as cinco famílias originais e sua sequência de receitas. O extended registra contagens por família (60/20/20% por split em lotes múltiplos de dez). Os perfis compartilham fórmulas: não concatenar lotes sem deduplicação entre lotes.

Os mapas são derivados da mesma fórmula e não exigem anotação manual. Não são iluminação física completa nem garantia artística.

Para gerar apenas receitas, use `--recipes-only`. Para reproduzir um PNG a partir de uma linha do manifesto:
```sh
python -m a7_dataset render --manifest out/pilot/manifest.jsonl --index 0 --output preview.png
```

Docker (CPU):
```sh
docker build -t a7-dataset:0.2 .
mkdir -p out
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/out:/data" a7-dataset:0.2 generate --count 5000 --seed 729 --size 96 --output /data/lote-001
```

Os dados gerados ficam fora do Git. Transfira lotes revisados ao Drive/Colab por operação explícita. Não publique imagens, pesos ou datasets automaticamente. O repositório é público; nenhuma licença de redistribuição é definida por este piloto.

## Materiais procedurais
```sh
python -m a7_dataset generate --profile extended --count 5000 --seed 729 --size 96 --maps --materials --output out/materials
python -m a7_dataset audit out/materials
python -m a7_dataset review --batch out/materials --by-material --output out/material-review.png
```
Cinco materiais originais (madeira, metal, pedra, couro e tecido), combinados com todas as famílias do perfil. Cada receita guarda a fórmula e os parâmetros da textura. Sem --materials o renderer e a sequência anteriores permanecem inalterados. Consulte [materiais](docs/MATERIALS.md).

## Objetos compostos
```sh
python -m a7_dataset generate --profile objects --count 60 --seed 729 --size 96 --maps --output out/objects
python -m a7_dataset audit out/objects
python -m a7_dataset review --batch out/objects --output out/object-review.png
```
Piloto com espada, escudo, árvore, casa, baú e torre. Cada receita registra partes, pais, posições, dimensões, materiais e ordem de camadas. O mapa parts identifica a parte visível por pixel. Materiais são incorporados ao perfil, sem usar --materials. Leia [composição](docs/COMPOSITION.md).

## Variações estruturais e contatos
```sh
python -m a7_dataset generate --profile objects-v2 --count 120 --seed 729 --size 96 --maps --output out/structures
python -m a7_dataset audit out/structures
```
Doze combinações categoria/variante, contatos verificáveis por pixel e receitas V2. O perfil objects original permanece disponível. Consulte [estruturas](docs/STRUCTURES.md).

## Diversidade geométrica de objetos
```sh
python -m a7_dataset generate --profile objects-diverse-v1 --count 120 --seed 729 --size 96 --maps --output out/diverse
python -m a7_dataset.diversity_report out/diverse
```
Perfil independente, 24 combinações programadas de categoria/variante/layout, variações contínuas de geometria e contatos recalculados na geração. Compatível com o contrato de grafo V1. Veja [diversidade](docs/DIVERSITY.md).

## Corpus supervisionado (piloto)
```sh
python -m a7_dataset generate --profile extended --count 100 --seed 729 --size 96 --recipes-only --output out/math
python -m a7_dataset generate --profile objects-v2 --count 120 --seed 729 --size 96 --recipes-only --output out/objects-math
python -m a7_dataset export-supervised out/math out/objects-math --output out/corpus
```
Exporta train.jsonl, validation.jsonl, test.jsonl e corpus.json com hashes. Entrada: texto em português e atributos; alvo: receita completa. Não é um treinamento nem uma aprovação de arte. Leia [corpus supervisionado](docs/SUPERVISED.md).

## Comandos de desenho e baseline
```sh
python -m a7_dataset baseline --corpus out/corpus
```
O contrato A7_DRAW_COMMANDS_V1 permite converter receitas em sequências de operações de dados e recuperar a receita sem perda. A referência determinística consulta somente o treino; categorias inéditas geram abstenção. No split OOD atual a cobertura esperada é zero, não uma falha de instalação. Veja [comandos e baseline](docs/COMMANDS.md).

## Tokenização para aprendizado
```sh
python -m a7_dataset tokenize --corpus out/corpus --split train --output out/train-tokens
python -m a7_dataset tokenize --corpus out/corpus --split train --input-mode text --output out/text-tokens
```
Vocabulário fixo, tokens categóricos e canal numérico float64 sem quantização das receitas; padding, máscaras NumPy e exportação por split. Não requer PyTorch. Veja [tokenização](docs/TOKENS.md).

## Experimento dentro de categorias conhecidas
```sh
python -m a7_dataset generate --profile extended --count 100 --seed 8101 --size 96 --recipes-only --output out/id-train
python -m a7_dataset generate --profile extended --count 50 --seed 8102 --size 96 --recipes-only --output out/id-validation
python -m a7_dataset generate --profile extended --count 50 --seed 8103 --size 96 --recipes-only --output out/id-test
python -m a7_dataset export-in-domain --train-batch out/id-train --validation-batch out/id-validation --test-batch out/id-test --output out/id-corpus
python -m a7_dataset baseline --corpus out/id-corpus
```
Experimento separado: apenas categorias originalmente de treino; grupos por seed global não atravessam splits. Mede variações paramétricas, não autoria de estruturas desconhecidas. Veja [protocolo de avaliação](docs/IN_DOMAIN.md).

## Vetores normalizados para o piloto neural
```sh
python -m a7_dataset export-vectors --corpus out/id-corpus --split train --output out/vector-train
python -m a7_dataset export-vectors --corpus out/id-corpus --split validation --output out/vector-validation
```
Onze campos numéricos em [-1,1], máscara de campos ativos e decoder restrito a primitivas, sem modificar o codec de tokens anterior. Composições ficam fora deste piloto. Veja [vetores](docs/VECTORS.md).

## Piloto neural opcional (CPU / Colab)
```sh
python -m pip install --index-url https://download.pytorch.org/whl/cpu -r experiments/requirements.txt
python -m experiments.primitive_pilot --corpus out/id-corpus --output out/neural-pilot --epochs 25
```
No Colab, use o PyTorch já disponível se compatível. O experimento é separado do gerador e não requer GPU. Usa atributos estruturados, não linguagem livre. Salva relatório, pesos NumPy locais e até seis previsões renderizadas. Consulte [piloto neural](docs/NEURAL_PILOT.md) antes de executar.

## Inferência experimental sem PyTorch
```sh
python -m a7_dataset.inference --model-run out/neural-pilot --attributes request.json --output out/candidate
```
Carrega pesos NPZ e relatório de uma execução explicitamente escolhida, verifica o contrato e gera receita, comandos e PNG (ou registra rejeição). Veja [contrato de inferência](docs/INFERENCE.md).

## Aprendizado de objetos compostos (V2)
```sh
python -m a7_dataset.object_export --corpus out/objects-corpus --output out/object-graphs
python -m experiments.object_pilot --corpus out/objects-corpus --output out/object-pilot --epochs 25
```
Corpus in-domain separado com perfil objects-v2; consulte [contrato e piloto de objetos](docs/OBJECT_LEARNING.md). Não reutiliza pesos de primitivas.

## Inferência de objetos compostos sem PyTorch
```sh
python -m a7_dataset.object_inference --model-run out/object-pilot --attributes object-request.json --output out/object-candidate
```
Modo raw preserva a predição original; modo topology restringe apenas escolhas categóricas legais e é avaliado separadamente. Veja [inferência e métricas](docs/OBJECT_INFERENCE.md).

## Anatomia procedural (piloto V0.6)
```sh
python -m a7_dataset.anatomy_batch --count 1000 --seed 729 --size 96 --output out/anatomy
```
Gerador independente de humanoides estilizados frontais, com 16 partes, 15 contatos, receitas e mapas. Veja [anatomia](docs/ANATOMY.md). Há um piloto de regressão de esqueleto, sem render neural completo.

## Esqueleto matemático
```sh
python -m a7_dataset.anatomy_rig_export --batch out/anatomy --output out/anatomy-rigs --verify-assets
```
Exporta somente treino por padrão, com transforms locais e cinemática direta. Veja [rig](docs/ANATOMY_RIG.md).

## Treino experimental de esqueleto
```sh
python -m experiments.anatomy_pilot --batch out/anatomy --output out/anatomy-pilot --epochs 25
```
Veja [piloto anatômico](docs/ANATOMY_PILOT.md). Aprende frames locais, não aparência.

## Inferência de esqueleto sem PyTorch
```sh
python -m a7_dataset.anatomy_inference --model-run out/anatomy-pilot --attributes anatomy-request.json --report-sha HASH_REPORT --weights-sha HASH_WEIGHTS --output out/rig-candidate
```
Recebe pesos explicitamente escolhidos e produz rig matemático, sem aparência. Veja [inferência anatômica](docs/ANATOMY_INFERENCE.md).

## Corpus de aparência de personagens
```sh
python -m a7_dataset.appearance_batch --count 150 --seed 729 --size 96 --output out/appearance
```
Roupas por cor/material e equipamento local de mão, compatíveis com os contratos de autoria do Asset Forge. Veja [aparência](docs/APPEARANCE.md).

## Exportação e piloto neural de aparência
```sh
python -m a7_dataset.appearance_export --batch out/appearance --output out/appearance-vectors
python -m experiments.appearance_pilot --batch out/appearance --output out/appearance-pilot --epochs 25
```
Veja [treino de aparência](docs/APPEARANCE_PILOT.md).

## Inferência portátil de aparência
```sh
python -m a7_dataset.appearance_inference --model-run out/appearance-pilot --attributes request.json --rig rig.json --report-sha HASH_REPORT --weights-sha HASH_WEIGHTS --output out/outfit
```
Veja [inferência de aparência](docs/APPEARANCE_INFERENCE.md). Também disponível no painel com um treino gerenciado.

## Corpus agrupado de quatro direções
```sh
python -m a7_dataset.directional_batch --manifest authored-jobs.jsonl --asset-checkout /path/asset --dataset-checkout /path/dataset-v062 --output out/directions
```
Renderiza jobs autorais explícitos com o executor fixado do Asset Forge, sem espelhar imagens. Veja [corpus multidirecional](docs/DIRECTIONAL.md).

## Propostas automáticas de quatro direções
```sh
python -m a7_dataset.directional_projection --count 50 --seed 729 --size 96 --previews --output out/projections
```
Gera jobs completos por identidade, ou diagnósticos de rejeição, sem espelhar PNG. Veja [projeção paramétrica](docs/DIRECTIONAL_PROJECTION.md).

## Gerenciador central de datasets
```sh
python -m a7_dataset.manager --root out/library generate --id geometry-001 --kind primitive --train-count 1000 --validation-count 200 --test-count 200
python -m a7_dataset.manager --root out/library list
python -m a7_dataset.manager --root out/library train --dataset geometry-001 --run model-001 --epochs 25
```
Geração e treino são operações independentes, com catálogo persistente, sem disparo por commit. Veja [gerenciador](docs/MANAGER.md). Para operar pela aba Actions com o runner existente, use os [workflows manuais da VPS](docs/VPS_MANAGER.md).

## Fila local de trabalhos

Enfileirar pedidos de geração/treino, executar explicitamente um trabalho, consultar progresso e falhas sem disparo por commit. Veja [fila persistente](docs/JOBS.md).

## Painel local Flask/Jinja2 e API para agentes
```sh
python -m pip install -r requirements.txt -r requirements-panel.txt
# Definir A7_PANEL_TOKEN com segredo forte no ambiente antes de iniciar.
python -m a7_dataset.panel --root out/library --port 8765
```
Abrir http://127.0.0.1:8765. Presets, prévia real, edição de parâmetros, fila e catálogo. Veja [painel e API](docs/PANEL.md).

## Auditoria e revisão
```sh
python -m a7_dataset audit out/pilot out/extended
python -m a7_dataset review --batch out/extended --per-family 3 --output out/review.png
```
A auditoria lê os lotes sem modificá-los; verifica hashes, formatos e splits, detecta IDs/pixels repetidos e sinaliza colisões de assinaturas visuais grosseiras. Retorna código 1 para duplicatas exatas, 2 para entrada inválida. Similaridades são avisos, não exclusões. A prévia não aprova arte. Consulte [auditoria](docs/AUDIT.md).

## Documentação

- [Contrato dos dados](docs/CONTRACT.md)
- [Roadmap](docs/ROADMAP.md)
- [Proposta de dataset unificado e versionado](docs/UNIFIED_DATASET.md)
- [Instruções para agentes](AGENTS.md)
- [MCP instalado, consulta de evidências e retomada de sessões](docs/MCP.md)

O Asset Forge V5.4 tem ponte experimental de primitivas, objetos e anatomia com revisões fixadas; roupas e quatro vistas são autoria procedural, não aprendizado. O executor NumPy anatômico agora pertence ao Dataset Forge; a migração do adaptador V5.0 depende de homologação. Há treinadores PyTorch opcionais para primitivas, objetos, esqueletos e aparência. Não há aprovação artística automática. A receita v0.1 não é o contrato de produção do A7. A execução na VPS sem AVX exige teste do NumPy e suas bibliotecas nativas no host.

O painel inclui laboratório de quatro direções com diagnósticos de visibilidade e exportação de job completo; veja [revisão multidirecional](docs/DIRECTIONAL_REVIEW.md).

- [Pedidos de renderização de assets via GitHub Actions](docs/ASSET_REQUESTS.md): JSON original público, receita/PNG/mapas/recibo, VPS opcional condicionada à configuração autorizada.

## Observabilidade neural

[Consultas, hashes e exportação privada de evidências de treino](docs/NEURAL_OBSERVABILITY.md).

## Geometria orgânica original

```sh
python -m a7_dataset.organic_batch --count 24 --seed 729 --size 96 --review --output out/organic
```
Pedras e folhas com irregularidade, relevo, detalhes de superfície e máscaras de material. [Contrato e revisão](docs/ORGANIC.md).

- [Madeira orgânica V0.7.6](docs/ORGANIC_WOOD.md): `python -m a7_dataset.organic_batch --profile wood-v1 --count 24 --review --output out/wood`.

- [Folhagem hierárquica V0.7.7](docs/ORGANIC_FOLIAGE.md): `python -m a7_dataset.organic_batch --profile foliage-v1 --count 24 --review --output out/foliage`; auditoria dos três perfis com `python -m a7_dataset.organic_audit out/foliage`.

- [Rochas e transições de materiais V0.7.8](docs/ORGANIC_ROCK.md): `python -m a7_dataset.organic_batch --profile rock-v1 --count 24 --review --output out/rock`.

- [Exportação supervisionada orgânica V0.7.9](docs/ORGANIC_EXPORT.md): quatro perfis, um split por execução, mapas verificados, sem treino.

- [Validação orgânica por grupos de seed V0.8.0](docs/ORGANIC_IN_DOMAIN.md): protocolo intra-domínio separado, madeira/folhagem/rochas, sem acesso ao teste oficial.

- [Revisão de qualidade V0.8.1](docs/QUALITY_REVIEW.md): matriz de famílias de treino, baseline congelado e perfis candidatos wood-v2/foliage-v2.

- [Acabamento de primitivas V0.8.2](docs/PRIMITIVE_FINISH.md): revisão pareada de seis formas e cinco materiais, preserva geometria e raster legado.

- [Acabamento de objetos V0.8.3](docs/OBJECT_FINISH.md): 12 pares train-only, detalhes por papel, suporte preservado.

- [Refinamento estrutural V0.8.4](docs/OBJECT_STRUCTURE_REVIEW.md): árvores e casas, seis pares e mapas recalculados, sem promoção.

- [Revisão anatômica frontal V0.8.5](docs/ANATOMY_FINISH_REVIEW.md): nove pares candidatos, topologia e pivôs preservados, mapas recalculados.

- [Revisão de rochas V0.8.6](docs/ROCK_FINISH_REVIEW.md): seis pares, facetas, fissuras e musgo condicionado ao relevo, sem promoção.

- [Cobertura de bordas V0.8.7](docs/EDGE_COVERAGE_REVIEW.md): supersampling isolado, núcleo preservado e mapas nativos separados.

- [Geometria primeiro V0.8.8](docs/GEOMETRY_FIRST.md): comandos JSON sem render RGB, 19 famílias e replay para fase visual posterior.

- [Currículo geométrico original V0.8.9](docs/GEOMETRY_CURRICULUM.md): primeiro lote de 1.000 programas Canvas 2D solicitado via Actions, sem imagens.

- [Pool de workers V0.9.0](workers/README.md): tarefas paralelas de indexação, geração, testes e revisão, com recibos e comandos curtos via Actions.

- [Relações geométricas V0.9.1](docs/GEOMETRY_TRANSFORMS.md): lote 002 de mil exemplos com transformações afins e subdivisão Bézier, via pool.

- [Relações e regiões V0.9.2](docs/GEOMETRY_RELATIONS.md): lote 003, interseções e booleanas exatas de retângulos, via pool.

- [Volumes e projeções V0.9.3](docs/GEOMETRY_VOLUME.md): lote 004 de 1000 lições 2.5D, via workers.

- [Composição semântica V0.9.4](docs/GEOMETRY_ASSEMBLIES.md): lote 005, 1000 objetos compostos com contatos e extrusões por parte.

- [Articulação planar V0.9.5](docs/GEOMETRY_ARTICULATION.md): lote 006 de 1000 lições de esqueletos e poses, sem imagens.

- [Contornos articulados V0.9.6](docs/GEOMETRY_CONTOURS.md): lote 007 de 1000 exemplos planejados de curvas fechadas ligadas a esqueletos.

- [Vegetação hierárquica V0.9.7](docs/GEOMETRY_VEGETATION.md): lote 008 de 1000 exemplos planejados de raízes, troncos, ramos e folhas, sem imagens.

- [Rochas, terrenos e relevo V0.9.8](docs/GEOMETRY_RELIEF.md): lote 009 de 1000 exemplos planejados de superfícies de altura, inclinação e curvas de nível, sem imagens.

- [Composições com restrições V0.9.9](docs/GEOMETRY_COMPOSITION.md): lote 010 de 1000 exemplos planejados de cenas, contatos e espaços livres.
- [Plano de escala](docs/DATASET_SCALE.md): 100 mil a 3 milhões, expansão condicionada a diversidade, auditoria e avaliação.

- [União de contornos V0.9.10](docs/GEOMETRY_UNION_CONTOURS.md): lote 011, 1000 exemplos planejados de união ortogonal exata, com cavidades e anéis.

- [Offsets ortogonais V0.9.11](docs/GEOMETRY_OFFSETS.md): lote 012, 1000 exemplos planejados de expansão e contração exatas com kernel quadrado.

- [Contatos Bézier V0.9.12](docs/GEOMETRY_BEZIER_CONTACTS.md): lote 013, 1000 exemplos planejados de interseções racionais em gráficos Bézier.

- [Recortes curvos V0.9.13](docs/GEOMETRY_CURVED_CUTOUTS.md): lote 014, 1000 exemplos planejados de cavidades e entalhes Bézier com áreas exatas.

- [Suavização seletiva V0.9.14](docs/GEOMETRY_SMOOTHING.md): lote 015, 1000 exemplos planejados de cantos Bézier quadráticos, pontas preservadas e área exata.

- [Inventário de cobertura Terrania V1](docs/TERRANIA_COVERAGE.md): lacunas por identidade e prioridades de novas receitas, snapshot fixado; não é homologação artística.

- [Arcos de fantasia V0.9.15](docs/GEOMETRY_FANTASY_BOWS.md): lote 016, 1100 exemplos planejados de onze perfis de ícones curvos com encaixes visuais.

- [Gerador por blocos V1 e lote 017](docs/GEOMETRY_SHARDS.md): geração retomável, recibos por bloco, auditoria SQLite e dez pictogramas de inventário (1000 exemplos planejados).

- [Catálogo e geração sob demanda V0.9.17](docs/GEOMETRY_CATALOG.md): 18 geradores registrados e lote 018 de 1500 ícones de cajados e bordões.

- [Núcleo geométrico de autoria — migração 01](docs/GEOMETRY_AUTHORING.md): operações Canvas e regiões explícitas via Python/API Flask, independentes de treino.

### Piloto de composição por descrição

- [Cajados editáveis a partir de uma descrição curta](docs/STAFF_COMPOSITION_BRIEFS.md) (baseline procedural, sem pesos).

## Pesquisa comparativa documentada

- [Auditoria modular de A7 Dataset Forge e GPT-Ada](docs/PESQUISA_GPT_ADA_MODULOS.md) — código e histórico fixados por revisão, capacidades públicas e limites da comparação.
- [Inventário rastreável por arquivo](docs/PESQUISA_GPT_ADA_INVENTARIO.csv).

## Contato para licenciamento

Para consultas sobre licenciamento de materiais de titularidade da Softdown, escreva para **softloady@gmail.com**. As licenças e permissões existentes permanecem inalteradas.
