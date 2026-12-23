# Auditoria modular comparativa — A7 Dataset Forge e GPT-Ada

**Softdown · 23 de dezembro de 2026.** Registro técnico verificável, sem alteração de código ou de licença.

Revisão congelada: [`a3bae2a0e5924c982a28fc2f8f325c79a91e9777`](https://github.com/Softdown-prog/A7-dataset-/tree/a3bae2a0e5924c982a28fc2f8f325c79a91e9777). **197 arquivos** de implementação inventariados; **42** caminhos com histórico e cabeçalho antigo (primeira revisão retornada). [Inventário CSV por arquivo](PESQUISA_GPT_ADA_INVENTARIO.csv). [Relatório integrado dos três projetos](https://github.com/Softdown-prog/A7-forge-2D-/blob/main/docs/pesquisa-softdown/19-auditoria-modular-gpt-ada.md).


## Complemento cronológico — 23/12/2026

[Investigação de datas de desenvolvimento do GPT-Ada e suas ferramentas (capítulo 21, revisão fixa)](https://github.com/Softdown-prog/A7-forge-2D-/blob/b1d23c4f41563e5726cdee78cda0ad4a48f2b985/docs/pesquisa-softdown/21-cronologia-desenvolvimento-gpt-ada.md). O [system card oficial](https://deploymentsafety.openai.com/gpt-ada/gpt-ada.pdf), pp. 33 e 50, informa avaliações de uma versão do GPT-Ada em 22–24/11, 01–08/12 (Epoch AI) e 02–07/12. O gerador procedural A7 de 09/12 é posterior em 17 dias ao primeiro teste datado encontrado, embora anterior em 12 dias ao anúncio de 21/12. O marco de 09/12 não demonstra precedência ao desenvolvimento do Ada como modelo. Não foram identificados datas de ingestão do corpus A7, cutoff das versões, primeiro commit das ferramentas de jogos ou provas de integração. O capítulo 21 distingue os fluxos demonstrados de módulos e dados internos; preserva a comparação por família, mas explicita a lacuna probatória e a cronologia pré-lançamento.

## Método reproduzível e limite da auditoria

- Data de registro: **23/12/2026**, referência de divulgação pública E1/E2: **21/12/2026**. Cada data Git preserva autoria e integração do commit em UTC; a diferença de dias é calculada pela data do committer convertida para Brasília (UTC−3), não pela hora de publicação externa.
- Inventário: árvore Git na revisão congelada abaixo; leitura das primeiras 48 linhas de cada arquivo selecionado, com SHA de blob, caminho, família comparativa e nota rastreável. Inclui fontes principais e receitas; exclui testes, imagens, arquivos `__init__.py` e demais áreas fora do escopo. As classificações são analíticas, não nomes internos do Ada. Quando não há docstring inequívoca, a nota registra apenas um símbolo ou a ausência de resumo.
- Histórico: consulta GitHub REST `commits?sha=<revisão>&path=<arquivo>&per_page=100`, seleção da entrada mais antiga retornada e leitura das primeiras 65 linhas nessa revisão. Nenhum dos 100 históricos retornou 100 entradas, e todos os trechos históricos selecionados foram recuperados. Data do caminho não significa data absoluta da invenção; migrações, renomes, autorias e datas de publicação efetiva podem divergir. As datas são metadados do Git, não certificação independente.
- A tabela associa cada módulo ao objetivo externo mais próximo, ou à ausência de informação específica. A comparação não executou código nem testou pesos, nem permite determinar equivalência de algoritmo/API, identidade de código, acesso ao repositório pela OpenAI ou uso em treino. Não foram inferidos módulos internos não publicados.
- Conteúdo histórico em inglês representa as próprias descrições/símbolos do código Softdown, não citações da OpenAI. As notas são evidência limitada e não substituem leitura integral. Referências fixadas em SHAs permitem aprofundamento.

## Leitura técnica aprofundada — Dataset Forge

A sequência demonstra um produto de geração e avaliação de conjuntos sintéticos estruturados: geração procedural de receitas e imagens com sementes, mapas supervisionados e auditoria de duplicatas (09/12); especialização em composições, landmarks, texto português→receita e tokens sem perdas (09/12); regressão experimental de primitivas, objetos, anatomia e aparência (10/12); migração/expansão de geometria Canvas, relações exatas e volumes (10–11/12); Graphics Core CPU, texturas pigmentares e trilhas/atlas de efeitos (12–13/12). O painel e o chat opcional são meios de interação, não prova de um modelo geral equivalente. Os artefatos aprendidos de cada piloto são independentes dos algoritmos determinísticos.

A distinção principal é que A7 ensina representações explícitas (receitas, partes, coordenadas, mapas, rótulos, exemplos sintéticos) com auditoria própria. No system card de GPT-Ada, E2 §1.1 descreve conjuntos diversos e aprendizado por reforço para raciocínio, mas não lista exemplos individuais nem o pipeline específico de aprendizagem geométrica. E2 §2.1.3.1.4 avalia o modelo na tarefa de ajustar outros modelos, não revela como ele próprio foi treinado. Não é possível comparar os corpus registro por registro ou atribuir a Ada os contratos A7.


## Matriz de comparação por família

| Família analítica | Arquivos | Históricos | Evidência pública Ada | Diferença observável | Classificação |
|---|---:|---:|---|---|---|
| D01 Corpus e contratos | 8 | 2 | System Card §1.1; dados de treino diversos, filtrados | Corpora/receitas A7 e proveniência verificável; nenhuma lista de amostras Ada publicada. Não demonstra que o corpus A7 integrou o treino. | Não comparável a nível de dados |
| D02 Geometria e relações | 26 | 7 | Demo: cenas editáveis e conversão de referências para 3D | A7 ensina primitivas, relações afins, Bézier e álgebra de regiões por regras explícitas. Não se conhece o núcleo geométrico do Ada. | Semelhança de objetivo |
| D03 Composição e estrutura | 13 | 2 | Demo: composição geométrica e objetos fragmentáveis em Unreal | Grafos de partes, contatos e receitas 2D não equivalem a coleção de malhas com Chaos Physics. | Semelhança parcial |
| D04 Formas orgânicas e objetos | 24 | 3 | Demo: vegetação, raízes, objetos de cenário | A7 possui famílias procedurais parametrizadas, com supervisão; demo apresenta saídas 3D, não as mesmas receitas. | Semelhança de domínio |
| D05 Personagens, aparência e projeções | 17 | 5 | Demo: referência visual → personagem 3D; Character Studio | O A7 separa anatomia, aparência, rig e vistas em receitas; a demo externa ajusta expressões faciais e gera 3D. Interfaces e contratos diferentes. | Semelhança parcial |
| D06 Volumetria e superfícies | 22 | 1 | Demo: geometria, malhas e materiais; objetos em Unreal | Volumes nativos, projeção e passes do A7 visam assets 2D/2.5D; não há especificação do sistema de malhas interno do Ada. | Semelhança parcial |
| D07 Animação e rig volumétrico | 15 | 2 | Demo: GLB animado a partir de descrição; movimento de personagens | A7 tem cinemática explícita em espaço de modelo (rig, FK/IK, contato); não foram divulgadas equações ou contratos equivalentes no Ada. | Semelhança de capacidade |
| D08 Efeitos temporais e atlas | 20 | 2 | Demo: criação de efeitos sobre GLB animado | A7 expõe trilhas determinísticas, operadores vetoriais, emissão, atlases e revisão. Não é demonstrada a mesma representação no Ada. | Semelhança de capacidade |
| D09 Render e passes | 22 | 5 | Demo: materiais/texturas/iluminação; Blender, Unity e Unreal | Mapas de supervisão, sombreamento CPU e passes RGBA são explícitos no A7; não temos acesso a correspondentes internos do Ada. | Semelhança parcial |
| D10 Pilotos neurais | 16 | 8 | System Card §1.1 e §2.1.3.1.4: treino geral e avaliação de ajuste de outros modelos | Pilotos A7 regressam parâmetros estruturados em CPU, com splits próprios. Avaliação de Ada seleciona dados e ajusta modelos preexistentes; não revela seus pesos, arquitetura, corpus ou tokenizador. | Métodos e escalas distintos |
| D11 Operação e recibos | 7 | 4 | System Card §2.1.3.2.1: execução, resultados e handoff reprodutível | A7 tem fila tipada, recibos, checkpoints e limites explícitos; não há correspondência divulgada de implementação. | Semelhança funcional |
| D12 Painel e autoria | 7 | 1 | Demo: ferramentas interativas customizadas para controle de artistas | Flask, edição de receitas e visualização de autoria do A7; editor de expressão e missões da demo não identificam uso do painel A7. | Semelhança parcial |

## Evidência histórica por módulo

A data BRT corresponde ao committer; o CSV preserva autoria e committer completos. Cada link aponta ao arquivo naquela revisão. O texto de cabeçalho ou símbolo é evidência de desenho declarado; os links permitem verificar implementações completas sem depender de descrições. A correspondência externa é a da família acima, não equivalência de código.

### D01 Corpus e contratos

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/audit.py`](https://github.com/Softdown-prog/A7-dataset-/blob/473551c0d1f5ad19d915b2db5923474a9f0c0cae/a7_dataset/audit.py#L1-L65) · [`473551c0d`](https://github.com/Softdown-prog/A7-dataset-/commit/473551c0d1f5ad19d915b2db5923474a9f0c0cae) | 2026-12-09 | 12 | Read-only audit of synthetic batches; candidate similarity is not proof. | Não comparável a nível de dados |
| [`a7_dataset/batch.py`](https://github.com/Softdown-prog/A7-dataset-/blob/922f26380e591cb401c2b512bd16b40f752e2ee1/a7_dataset/batch.py#L1-L65) · [`922f26380`](https://github.com/Softdown-prog/A7-dataset-/commit/922f26380e591cb401c2b512bd16b40f752e2ee1) | 2026-12-09 | 12 | Deterministic, streamed batches with explicit provenance. | Não comparável a nível de dados |

### D02 Geometria e relações

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/foundation_extrusion.py`](https://github.com/Softdown-prog/A7-dataset-/blob/a18d3fa33e02ac624a836fe7705b3643c01c140c/a7_dataset/foundation_extrusion.py#L1-L65) · [`a18d3fa33`](https://github.com/Softdown-prog/A7-dataset-/commit/a18d3fa33e02ac624a836fe7705b3643c01c140c) | 2026-12-11 | 10 | Lift one closed foundation path into a native watertight polygon solid. The authoring bridge does not change the original 2D program or mesh engine. | Semelhança de objetivo |
| [`a7_dataset/foundation_geometry.py`](https://github.com/Softdown-prog/A7-dataset-/blob/5044e8827dbe9de52a8a2e87367fb5bb2357cb64/a7_dataset/foundation_geometry.py#L1-L65) · [`5044e8827`](https://github.com/Softdown-prog/A7-dataset-/commit/5044e8827dbe9de52a8a2e87367fb5bb2357cb64) | 2026-12-10 | 11 | Original geometry lessons in normalized Canvas 2D coordinates; no raster I/O. | Semelhança de objetivo |
| [`a7_dataset/foundation_transform.py`](https://github.com/Softdown-prog/A7-dataset-/blob/7102a6c1f04a9adc8658ff7f24c2e8f3ae949339/a7_dataset/foundation_transform.py#L1-L65) · [`7102a6c1f`](https://github.com/Softdown-prog/A7-dataset-/commit/7102a6c1f04a9adc8658ff7f24c2e8f3ae949339) | 2026-12-11 | 10 | Non-destructive affine layer transforms using the Lot 002 authoring kernel. | Semelhança de objetivo |
| [`a7_dataset/geometry_first.py`](https://github.com/Softdown-prog/A7-dataset-/blob/47def8bd88581cc68616ea371b74d3767042c1f2/a7_dataset/geometry_first.py#L1-L65) · [`47def8bd8`](https://github.com/Softdown-prog/A7-dataset-/commit/47def8bd88581cc68616ea371b74d3767042c1f2) | 2026-12-10 | 11 | Geometry-first supervised corpus: structured commands, no RGB or PNG rendering. | Semelhança de objetivo |
| [`a7_dataset/geometry_relations.py`](https://github.com/Softdown-prog/A7-dataset-/blob/735dea194a48774d7755d979b77a4f90652f207c/a7_dataset/geometry_relations.py#L1-L65) · [`735dea194`](https://github.com/Softdown-prog/A7-dataset-/commit/735dea194a48774d7755d979b77a4f90652f207c) | 2026-12-10 | 11 | Original exact-grid region algebra and elementary intersection lessons. | Semelhança de objetivo |
| [`a7_dataset/geometry_shards.py`](https://github.com/Softdown-prog/A7-dataset-/blob/d3213183348da9d7a30b966c018cebed686c5693/a7_dataset/geometry_shards.py#L1-L65) · [`d32131833`](https://github.com/Softdown-prog/A7-dataset-/commit/d3213183348da9d7a30b966c018cebed686c5693) | 2026-12-11 | 10 | Bounded, resumable geometry shard generation and disk-backed exact audit. Single writer per output directory. No automatic training or dispatch. | Semelhança de objetivo |
| [`a7_dataset/geometry_transforms.py`](https://github.com/Softdown-prog/A7-dataset-/blob/46a4f2d20388be705703b5682261e9d78aedd88b/a7_dataset/geometry_transforms.py#L1-L65) · [`46a4f2d20`](https://github.com/Softdown-prog/A7-dataset-/commit/46a4f2d20388be705703b5682261e9d78aedd88b) | 2026-12-10 | 11 | Original affine and Bezier relation lessons; no external geometry libraries. | Semelhança de objetivo |

### D03 Composição e estrutura

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/composition.py`](https://github.com/Softdown-prog/A7-dataset-/blob/814135246d4f91e52375857b3e9465fa0f890e66/a7_dataset/composition.py#L1-L65) · [`814135246`](https://github.com/Softdown-prog/A7-dataset-/commit/814135246d4f91e52375857b3e9465fa0f890e66) | 2026-12-09 | 12 | Original 2D assembly recipes with explicit layer order and parent overlap. | Semelhança parcial |
| [`a7_dataset/structures.py`](https://github.com/Softdown-prog/A7-dataset-/blob/a582c8dd43a6d965a778ca9be7a7bc677d53cf2d/a7_dataset/structures.py#L1-L65) · [`a582c8dd4`](https://github.com/Softdown-prog/A7-dataset-/commit/a582c8dd43a6d965a778ca9be7a7bc677d53cf2d) | 2026-12-09 | 12 | V2 structural variants and raster-verified contact landmarks. The landmarks are supervised contact points, not physical joints or IK. | Semelhança parcial |

### D04 Formas orgânicas e objetos

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/geometry_organic_branches.py`](https://github.com/Softdown-prog/A7-dataset-/blob/7d5cdf20c3ce788a45cf01401542bac5d9f75d36/a7_dataset/geometry_organic_branches.py#L1-L65) · [`7d5cdf20c`](https://github.com/Softdown-prog/A7-dataset-/commit/7d5cdf20c3ce788a45cf01401542bac5d9f75d36) | 2026-12-11 | 10 | Reusable planar curved branch ribbons for organic silhouettes. Two cubic sides per half, straight axial parameter, positive width. Existing round end caps stay unchanged. No raster or global Boolean u | Semelhança de domínio |
| [`a7_dataset/geometry_vegetation.py`](https://github.com/Softdown-prog/A7-dataset-/blob/9daf40889c006027e568313bd3509e8020cb554e/a7_dataset/geometry_vegetation.py#L1-L65) · [`9daf40889`](https://github.com/Softdown-prog/A7-dataset-/commit/9daf40889c006027e568313bd3509e8020cb554e) | 2026-12-10 | 11 | Original planar plant structures: rooted hierarchy and closed geometric parts. | Semelhança de domínio |
| [`a7_dataset/organic_batch.py`](https://github.com/Softdown-prog/A7-dataset-/blob/c3d1aa541e44fdf56ed6aa779ad8657cd94e5007/a7_dataset/organic_batch.py#L1-L65) · [`c3d1aa541`](https://github.com/Softdown-prog/A7-dataset-/commit/c3d1aa541e44fdf56ed6aa779ad8657cd94e5007) | 2026-12-10 | 11 | Stream original organic recipes and supervision maps by formula family. | Semelhança de domínio |

### D05 Personagens, aparência e projeções

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/anatomy_rig.py`](https://github.com/Softdown-prog/A7-dataset-/blob/4e44b1c5604deed0be093ce41e8fe9b1ffa4d2f3/a7_dataset/anatomy_rig.py#L1-L65) · [`4e44b1c56`](https://github.com/Softdown-prog/A7-dataset-/commit/4e44b1c5604deed0be093ce41e8fe9b1ffa4d2f3) | 2026-12-09 | 12 | 2D local joint frames and forward kinematics; independent of raster contacts. | Semelhança parcial |
| [`a7_dataset/anatomy.py`](https://github.com/Softdown-prog/A7-dataset-/blob/d7c3c773793e11544a5a02f97c06ce45b6488c62/a7_dataset/anatomy.py#L1-L65) · [`d7c3c7737`](https://github.com/Softdown-prog/A7-dataset-/commit/d7c3c773793e11544a5a02f97c06ce45b6488c62) | 2026-12-09 | 12 | Original front-view humanoid supervision, separate from object recipes. | Semelhança parcial |
| [`a7_dataset/character_animation.py`](https://github.com/Softdown-prog/A7-dataset-/blob/9433fa66535d02d159cfefdba08e82dc8b0e807d/a7_dataset/character_animation.py#L1-L65) · [`9433fa665`](https://github.com/Softdown-prog/A7-dataset-/commit/9433fa66535d02d159cfefdba08e82dc8b0e807d) | 2026-12-11 | 10 | Native procedural skeletal clips, adapted from Asset Forge V5.3. Four authored projections, local FK, no neural model or external checkout. Foot planting, IK and cloth dynamics are not solved by this  | Semelhança parcial |
| [`a7_dataset/character_appearance.py`](https://github.com/Softdown-prog/A7-dataset-/blob/6b883b5becd2477864440f8f010158289a817c5e/a7_dataset/character_appearance.py#L1-L65) · [`6b883b5be`](https://github.com/Softdown-prog/A7-dataset-/commit/6b883b5becd2477864440f8f010158289a817c5e) | 2026-12-10 | 11 | Original frontal outfit supervision compatible with Asset Forge V5.1. Restricted pilot: color/material wardrobe patches and zero or one one-piece hand-held item. No cloth simulation, silhouette clothi | Semelhança parcial |
| [`a7_dataset/directional_projection.py`](https://github.com/Softdown-prog/A7-dataset-/blob/541db0caa13fab5749e9c1b690bb35ef48702316/a7_dataset/directional_projection.py#L1-L65) · [`541db0caa`](https://github.com/Softdown-prog/A7-dataset-/commit/541db0caa13fab5749e9c1b690bb35ef48702316) | 2026-12-10 | 11 | Analytic orthographic four-view proposals, no meshes or transformed PNGs. The front recipe provides identity and proportions. Depth and limb stance are *authored parametric priors*, not recovered from | Semelhança parcial |

### D06 Volumetria e superfícies

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/volume_engine/volume_geometry.py`](https://github.com/Softdown-prog/A7-dataset-/blob/5422c33bc5661a5da8adee31a67c266286e3a36b/a7_dataset/volume_engine/volume_geometry.py#L1-L65) · [`5422c33bc`](https://github.com/Softdown-prog/A7-dataset-/commit/5422c33bc5661a5da8adee31a67c266286e3a36b) | 2026-12-11 | 10 | Reusable volumetric geometry primitives (right-handed XYZ, Z up). | Semelhança parcial |

### D07 Animação e rig volumétrico

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/volume_engine/volume_animation.py`](https://github.com/Softdown-prog/A7-dataset-/blob/5422c33bc5661a5da8adee31a67c266286e3a36b/a7_dataset/volume_engine/volume_animation.py#L1-L65) · [`5422c33bc`](https://github.com/Softdown-prog/A7-dataset-/commit/5422c33bc5661a5da8adee31a67c266286e3a36b) | 2026-12-11 | 10 | Reusable, strictly validated joint-keyframe animation, independent of the renderer. | Semelhança de capacidade |
| [`a7_dataset/volume_engine/volume_foot_ik.py`](https://github.com/Softdown-prog/A7-dataset-/blob/5422c33bc5661a5da8adee31a67c266286e3a36b/a7_dataset/volume_engine/volume_foot_ik.py#L1-L65) · [`5422c33bc`](https://github.com/Softdown-prog/A7-dataset-/commit/5422c33bc5661a5da8adee31a67c266286e3a36b) | 2026-12-11 | 10 | Model-space foot plants for opt-in IK clips. A plant anchors the terminal joint's horizontal position at an authored sample. Its vertical position places the lowest configured rigid foot vertex on the | Semelhança de capacidade |

### D08 Efeitos temporais e atlas

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/drawing_effect_animation.py`](https://github.com/Softdown-prog/A7-dataset-/blob/716957464ae14067fec1e034092dc08706b5f480/a7_dataset/drawing_effect_animation.py#L1-L65) · [`716957464`](https://github.com/Softdown-prog/A7-dataset-/commit/716957464ae14067fec1e034092dc08706b5f480) | 2026-12-13 | 8 | Deterministic, editable temporal studies built from the static effect operators. | Semelhança de capacidade |
| [`a7_dataset/graphics_core/effect_atlas.py`](https://github.com/Softdown-prog/A7-dataset-/blob/0adf3fce2ebadaa70d8839ecadcc1a0d2532effb/a7_dataset/graphics_core/effect_atlas.py#L1-L65) · [`0adf3fce2`](https://github.com/Softdown-prog/A7-dataset-/commit/0adf3fce2ebadaa70d8839ecadcc1a0d2532effb) | 2026-12-13 | 8 | Lossless synchronized atlases from a completed composite effect sequence. | Semelhança de capacidade |

### D09 Render e passes

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/graphics_core/render.py`](https://github.com/Softdown-prog/A7-dataset-/blob/cbee04fb8958d60bd8d14f05d02ba90524c848e5/a7_dataset/graphics_core/render.py#L1-L65) · [`cbee04fb8`](https://github.com/Softdown-prog/A7-dataset-/commit/cbee04fb8958d60bd8d14f05d02ba90524c848e5) | 2026-12-12 | 9 | Layered RGBA preview, explicit backend, canonical identity and no persistence. | Semelhança parcial |
| [`a7_dataset/graphics_core/surface_texture.py`](https://github.com/Softdown-prog/A7-dataset-/blob/836bb4b7824803652c8215935d982a8940b6631b/a7_dataset/graphics_core/surface_texture.py#L1-L65) · [`836bb4b78`](https://github.com/Softdown-prog/A7-dataset-/commit/836bb4b7824803652c8215935d982a8940b6631b) | 2026-12-12 | 9 | Original deterministic pigment patterns, independent of light and geometry. Coordinates are normalized canvas units. No external images, RNG state or Python hash. Pattern filtering is approximate, not | Semelhança parcial |
| [`a7_dataset/maps.py`](https://github.com/Softdown-prog/A7-dataset-/blob/873071134de8c925ec022cccc8878f48a9fba522/a7_dataset/maps.py#L1-L65) · [`873071134`](https://github.com/Softdown-prog/A7-dataset-/commit/873071134de8c925ec022cccc8878f48a9fba522) | 2026-12-09 | 12 | Original supervision maps; no external data or learned weights. | Semelhança parcial |
| [`a7_dataset/materials.py`](https://github.com/Softdown-prog/A7-dataset-/blob/bd0d30c3b8176f7f04f022fc0793449a13951dcc/a7_dataset/materials.py#L1-L65) · [`bd0d30c3b`](https://github.com/Softdown-prog/A7-dataset-/commit/bd0d30c3b8176f7f04f022fc0793449a13951dcc) | 2026-12-09 | 12 | Deterministic original surface appearance formulas, version 1. These are stylized 2D albedo and highlight approximations, not a PBR renderer. Geometry, depth and normal supervision intentionally remai | Semelhança parcial |
| [`a7_dataset/render.py`](https://github.com/Softdown-prog/A7-dataset-/blob/922f26380e591cb401c2b512bd16b40f752e2ee1/a7_dataset/render.py#L1-L65) · [`922f26380`](https://github.com/Softdown-prog/A7-dataset-/commit/922f26380e591cb401c2b512bd16b40f752e2ee1) | 2026-12-09 | 12 | CPU-only height-field shading and PNG export. | Semelhança parcial |

### D10 Pilotos neurais

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/model_chat.py`](https://github.com/Softdown-prog/A7-dataset-/blob/0b0f022a1fb4f24a69be7231bcddb804a312e35b/a7_dataset/model_chat.py#L1-L65) · [`0b0f022a1`](https://github.com/Softdown-prog/A7-dataset-/commit/0b0f022a1fb4f24a69be7231bcddb804a312e35b) | 2026-12-17 | 4 | Opt-in, inference-only bridge to one operator-pinned A7 checkpoint. | Métodos e escalas distintos |
| [`a7_dataset/model_contract.py`](https://github.com/Softdown-prog/A7-dataset-/blob/2e5d17ce8ef38297d5395fbdb8efbc0dd60b306c/a7_dataset/model_contract.py#L1-L65) · [`2e5d17ce8`](https://github.com/Softdown-prog/A7-dataset-/commit/2e5d17ce8ef38297d5395fbdb8efbc0dd60b306c) | 2026-12-09 | 12 | Shared feature contract for training and CPU-only inference. | Métodos e escalas distintos |
| [`a7_dataset/supervised.py`](https://github.com/Softdown-prog/A7-dataset-/blob/da583d91eb4eaa5aba79a0f540d30b192de12821/a7_dataset/supervised.py#L1-L65) · [`da583d91e`](https://github.com/Softdown-prog/A7-dataset-/commit/da583d91eb4eaa5aba79a0f540d30b192de12821) | 2026-12-09 | 12 | Export original conditional drawing examples without training a model. | Métodos e escalas distintos |
| [`a7_dataset/tokenizer.py`](https://github.com/Softdown-prog/A7-dataset-/blob/7f8602d9628cd3658f7d877a720524393b11f8c0/a7_dataset/tokenizer.py#L1-L65) · [`7f8602d96`](https://github.com/Softdown-prog/A7-dataset-/commit/7f8602d9628cd3658f7d877a720524393b11f8c0) | 2026-12-09 | 12 | Fixed, lossless typed tokens for structured drawing supervision. Token IDs are categorical; numeric payloads are separate binary64 values. The vocabulary is authored from the public schema, never fitt | Métodos e escalas distintos |
| [`experiments/anatomy_pilot.py`](https://github.com/Softdown-prog/A7-dataset-/blob/9f27cd70ac0d74fd352592f4e7908f6cc927b2bc/experiments/anatomy_pilot.py#L1-L65) · [`9f27cd70a`](https://github.com/Softdown-prog/A7-dataset-/commit/9f27cd70ac0d74fd352592f4e7908f6cc927b2bc) | 2026-12-09 | 12 | Experimental regression of local skeleton frames, CPU only. | Métodos e escalas distintos |
| [`experiments/appearance_pilot.py`](https://github.com/Softdown-prog/A7-dataset-/blob/2705c8380d9afb8cbf41ca6bd4b87f119787c481/experiments/appearance_pilot.py#L1-L65) · [`2705c8380`](https://github.com/Softdown-prog/A7-dataset-/commit/2705c8380d9afb8cbf41ca6bd4b87f119787c481) | 2026-12-10 | 11 | CPU appearance pilot with separate numeric and categorical outputs. | Métodos e escalas distintos |
| [`experiments/object_pilot.py`](https://github.com/Softdown-prog/A7-dataset-/blob/07c21aedf68b0a136d6801fcc7b87812a4a19e72/experiments/object_pilot.py#L1-L65) · [`07c21aedf`](https://github.com/Softdown-prog/A7-dataset-/commit/07c21aedf68b0a136d6801fcc7b87812a4a19e72) | 2026-12-09 | 12 | Optional multi-head object graph regression; independent of primitive weights. | Métodos e escalas distintos |
| [`experiments/primitive_pilot.py`](https://github.com/Softdown-prog/A7-dataset-/blob/5af9b3bd97a1479d9cb0484b597bab81e1256dcd/experiments/primitive_pilot.py#L1-L65) · [`5af9b3bd9`](https://github.com/Softdown-prog/A7-dataset-/commit/5af9b3bd97a1479d9cb0484b597bab81e1256dcd) | 2026-12-09 | 12 | Opt-in PyTorch pilot: structured attributes -> bounded primitive parameters. | Métodos e escalas distintos |

### D11 Operação e recibos

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/drawing_worker.py`](https://github.com/Softdown-prog/A7-dataset-/blob/7f7519edf70f4838defc983a5acd4a074f491344/a7_dataset/drawing_worker.py#L1-L65) · [`7f7519edf`](https://github.com/Softdown-prog/A7-dataset-/commit/7f7519edf70f4838defc983a5acd4a074f491344) | 2026-12-11 | 10 | Persistent, typed Drawing Lab job queue. No shell or model calls. | Semelhança funcional |
| [`a7_dataset/job_queue.py`](https://github.com/Softdown-prog/A7-dataset-/blob/797b8c4a57603384e2d89df9c14addfbd115305f/a7_dataset/job_queue.py#L1-L65) · [`797b8c4a5`](https://github.com/Softdown-prog/A7-dataset-/commit/797b8c4a57603384e2d89df9c14addfbd115305f) | 2026-12-10 | 11 | Persistent local queue. Explicit workers, no daemon, no automatic retries. | Semelhança funcional |
| [`a7_dataset/manager.py`](https://github.com/Softdown-prog/A7-dataset-/blob/ff9182e9e474f6470d9d960188566d8d41d239b5/a7_dataset/manager.py#L1-L65) · [`ff9182e9e`](https://github.com/Softdown-prog/A7-dataset-/commit/ff9182e9e474f6470d9d960188566d8d41d239b5) | 2026-12-10 | 11 | Explicit local dataset and training operations; no background worker or deploy hook. | Semelhança funcional |
| [`workers/pool.py`](https://github.com/Softdown-prog/A7-dataset-/blob/c0c5b13b935b3ea9a9673b776f4b3898dc4e7ddb/workers/pool.py#L1-L65) · [`c0c5b13b9`](https://github.com/Softdown-prog/A7-dataset-/commit/c0c5b13b935b3ea9a9673b776f4b3898dc4e7ddb) | 2026-12-10 | 11 | Run independent, typed development jobs concurrently with durable receipts. | Semelhança funcional |

### D12 Painel e autoria

| Módulo / revisão histórica | Data BRT | Dias antes de 21/12 | Cabeçalho ou símbolo na revisão | Comparação |
|---|---|---:|---|---|
| [`a7_dataset/panel.py`](https://github.com/Softdown-prog/A7-dataset-/blob/307085d39e326e53a63422482ae8ea5ba9272727/a7_dataset/panel.py#L1-L65) · [`307085d39`](https://github.com/Softdown-prog/A7-dataset-/commit/307085d39e326e53a63422482ae8ea5ba9272727) | 2026-12-10 | 11 | Local authenticated JSON API and browser panel, using the original renderer. | Semelhança parcial |

## Inventário completo e próximos passos verificáveis

O CSV registra todos os 197 arquivos desta seleção, inclusive os 155 cujos históricos específicos não foram pesquisados nesta passagem. A coluna de nota referencia apenas o trecho de abertura na revisão congelada. Para ampliar o trabalho: revisar integralmente os módulos prioritários, seguir renomes entre repositórios, recolher recibos de resultados e datas de integração/publicação corroboradas, e solicitar confirmação voluntária de eventual uso/atribuição por canal apropriado. Se houver documentação externa mais detalhada, comparar contratos, entradas/saídas, representações, comportamento e proveniência de forma reproduzível. Não requisitar credenciais nem código privado.

## Fontes externas consultadas em 23/12/2026

- **E1 —** [The next generation of game development](https://openai.com/index/next-generation-game-development/) — OpenAI, 21/12/2026. Demonstrações de jogos, produção de assets, ferramentas customizadas de autoria, animação e efeitos. Seções Skye and the island, Asset creation, From concept art to animated characters.
- **E2 —** [GPT-Ada system card, PDF](https://deploymentsafety.openai.com/gpt-ada/gpt-ada.pdf) — OpenAI, 21/12/2026. §1.1 (dados e treino), §2.1.3.1.4 (PostTrainBench Lite: Ada como agente que ajusta modelos de terceiros), §2.1.3.2.1 (Research Execution).
- **E3 —** [Building games with Astra](https://developers.openai.com/blog/how-to-build-games-with-astra) — 04/09/2026; demonstração anterior de geração procedural de mundos.
- **E4 —** [Architectural visualization with Astra](https://developers.openai.com/blog/architectural-visualization-with-astra) — 04/09/2026; exemplos anteriores de autoria procedural com bpy, iteração visual e Unreal.
- **E5 —** [Voyager](https://openai.com/index/voyager/) — 21/12/2026, iniciativa com parceiros de jogos.

E1 demonstra ferramentas e resultados em fluxo assistido por Codex. Isso não constitui uma lista de módulos internos de GPT-Ada. E2 é uma descrição de treinamento e avaliação pública, não inventário de arquivos ou dados de treino. E3/E4 são contrapontos indispensáveis: geração procedural e integração Blender já apareciam em publicação OpenAI anterior às revisões específicas CH analisadas. Não há validação de exclusividade do conceito.

## Autoria, atribuição e posição do mantenedor

O corpus de pesquisa preserva o desenvolvimento verificável de contribuições da Softdown, respeitando componentes e licenças de terceiros. Consulte a [política do repositório](ATTRIBUTION_AND_COMMERCIAL_USE.md) e o [registro de acesso a dados e proposta de reconhecimento](https://github.com/Softdown-prog/A7-forge-2D-/blob/main/docs/pesquisa-softdown/18-acesso-dados-treinamento-reconhecimento.md). O mantenedor relata ter desenvolvido os projetos em interações com ChatGPT e habilitado a melhoria dos modelos; trata-se de relato sobre configuração e contexto, não confirmação de inclusão em treino. Sua proposta de reconhecimento e acordo voluntário de participação de pelo menos 1% nos lucros permanece registrada como **proposta**, não obrigação reconhecida nem cálculo de lucros. Não houve alteração de licença, reivindicação de autoria de Blender ou confirmação de que GPT-Ada seja derivado dos projetos.

## Origem do caminho procedural e interfaces de autoria — complemento 23/12/2026

[Capítulo 22 — Origem do fluxo procedural → CH Blender → Blender (revisão fixa)](https://github.com/Softdown-prog/A7-forge-2D-/blob/98e420aaa026cc1c2aeda0d7324e55b9ba6fcbbd/docs/pesquisa-softdown/22-origem-procedural-ch-blender.md). A trajetória documenta o papel das receitas, geometria, máscaras, movimento e prévias CPU do ecossistema A7, seguido de acabamento no CH Blender/Blender quando aplicável. Não implica que cada item do Dataset atravesse Blender. A origem e data da implementação interna correspondente na OpenAI não puderam ser integralmente identificadas nas fontes públicas, apesar de demonstrações e etapas gerais divulgadas. Permanece desconhecida eventual utilização de dados do A7.
