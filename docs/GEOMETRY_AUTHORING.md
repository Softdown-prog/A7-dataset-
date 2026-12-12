# Núcleo geométrico de autoria — migração 01

O Dataset Forge passa a oferecer operações determinísticas de desenho independentes de treinamento, via Python e pela API Flask autenticada existente. O código de origem foi preservado no Asset Forge durante a transição, até validar a compatibilidade dos consumidores e dos verificadores independentes.

## Proveniência

Repositório Softdown-prog/A7-forge-2D-, revisão 0aba165e8c8e8cbf4c3a8ebf44b26dd12cdb0b44:
- `tools/visitor_forge_2d/src/visitor_forge_2d/core/canvas_geometry.py` (blob edbc1fdc9d9ff45e2666c56e4091f712ddc2d990).
- `tools/visitor_forge_2d/src/visitor_forge_2d/core/region_geometry.py` (blob dda358a06ed077726e995d29916c13cc8b09d1dc).

Os dois kernels são transferidos sem alterar suas fórmulas. `geometry_authoring.py` adapta a chamada explícita, sem dependência de pesos, sem leitura de corpus e sem gravação persistente. Não substituir os geradores ou verificadores de treino nesta etapa.

## Uso

`GET /api/v1/capabilities` anuncia `geometry_authoring`. A chamada `POST /api/v1/geometry-operation` usa a mesma autenticação e o limite de corpo do painel. Exemplo de corpo:

```json
{"schema":"A7_GEOMETRY_OPERATION_V1","kernel":"canvas","source":{"operation":"quadratic_split","control_points":[[0.1,0.1],[0.5,0.9],[0.9,0.1]],"t":0.5}}
```

Em Python, use `from a7_dataset.geometry_authoring import execute`, passando o mesmo dicionário. O resultado contém os dois programas de curva e os pontos de controle.

Canvas: translação, rotação, escalas, reflexão, cisalhamento, composição, inversão e subdivisão de curvas quadráticas/cúbicas. Transformações aceitam programas explícitos moveTo, lineTo, quadraticCurveTo, bezierCurveTo, closePath; não aceitam todos os comandos do currículo. Coordenadas do kernel seguem normalized_xy_y_down; não converter automaticamente para o espaço de primitivas do painel [-1,1].

Regiões: interseções de segmentos e fronteiras de círculos, união, interseção, diferença e XOR de dois retângulos em grade inteira 0..1000. Exemplo:

```json
{"schema":"A7_GEOMETRY_OPERATION_V1","kernel":"region","source":{"operation":"union","grid":1000,"a_rect_grid":[100,100,500,500],"b_rect_grid":[300,300,700,700]}}
```

A saída booleana é partição retangular sem sobreposição, não contorno arbitrário. Os comandos rect da saída não podem ser enviados diretamente ao transformador Canvas restrito. A API não é um renderer de caminhos livres, não altera receitas antigas nem os encaixes do painel. Não há nova interface gráfica nesta fase. Resultados precisam de integração posterior com rasterização para gerar PNG. A saída não é arte ou dado de treino aprovado.

## Próximas etapas

Adaptar programas geométricos ao compositor/renderizador, revisar cobertura dos demais lotes e integrar articulação planar, contornos articulados e exportação de animações. Antes de retirar ferramentas do Forge, validar paridade e consumidores, preservando oráculos independentes. Não executar CI, treinamento ou deploy como parte desta migração.

## Refinamento de autoria 1A — fundamentos explícitos (lote 001)

O kernel `foundation` da API existente aceita `source.family` e
`source.parameters`. Não chama make(), não sorteia seed, não lê amostras
e não escreve corpus. Reutiliza o contrato Canvas e o validador original
de foundation_geometry.py, sem alterar o gerador histórico. As dez
famílias são anunciadas em geometry_authoring.foundation.families:

| Família | Parâmetros |
| --- | --- |
| point | position [x,y] |
| segment | start, end |
| polyline | vertices (3–6) |
| quadratic | control_points (3) |
| cubic | control_points (4) |
| circle | center, radius |
| ellipse | center, radii [rx,ry], angle |
| rectangle | origin, width, height |
| triangle | vertices (3) |
| regular_polygon | center, radius, angle, sides (5–10) |

Exemplo: POST /api/v1/geometry-operation autenticado.
```json
{"schema":"A7_GEOMETRY_OPERATION_V1","kernel":"foundation","source":{"family":"circle","parameters":{"center":[0.5,0.5],"radius":0.2}}}
```

Retorna result.family, result.program e result.program_sha256; mantém
flags de não aprovação. O ponto não pinta pixels sozinho. Não arredonda
parâmetros explicitamente informados nem os vértices do polígono regular.
Mantém os limites do validador original (margem .01–.99, suporte conservador
para elipses, comprimento de segmento maior que 1e-5 e área de polígono
maior que .001), e exige corda não degenerada para curvas abertas. Esses
limites são deliberadamente da primeira etapa, não uma especificação
final de desenho livre. As curvas e caminhos lineares são compatíveis
com o transformador atual; arc, ellipse e rect ainda não são.
Sem interface de edição nova ou rasterização nesta etapa. Seis testes
unittest escritos, incluindo todas as famílias, medidas, compatibilidade
de Bézier, rejeição e API autenticada; execução Python pendente.
Próximo: visualização de todos os comandos, incluindo círculos e elipses,
com composição de caminhos em camadas, mantendo autoria separada do corpus.

## Refinamento de autoria 1B — rasterização das dez famílias

O novo POST /api/v1/foundation-preview usa Bearer e anuncia contrato
A7_FOUNDATION_PREVIEW_V1 no GET capabilities. Recebe family e program
da operação de autoria 1A (ou programa original válido), size, style
e supersample opcional (1, 2 ou 4; padrão 4). Exemplo:

```json
{"family":"circle","program":{"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down","commands":[{"op":"arc","args":[0.5,0.5,0.2,0,6.283185307179586,false]},{"op":"closePath","args":[]}]},"size":96,"style":{"fill":[65,140,210,255],"stroke":[210,80,45,255],"stroke_width":2},"supersample":4}
```

Tamanho 32–1024 px quadrado. Cores RGBA8 com alfa positivo ou null
(sem pintura); stroke_width em pixels finais, zero se não há stroke,
.25 até size caso contrário. Formas abertas só recebem traço; ponto
tem marcador redondo explícito. O original do lote 001 continua sem
pintura. Preenchimento seguido de traço com composição alfa; junções
e extremidades arredondadas. Curvas são aproximadas por segmentos
somente na rasterização, com limite analítico de desvio da corda
de .125 pixel na resolução supersampled. Pillow aproxima a cobertura
discreta; não é equivalência pixel a pixel com Canvas de navegador.
BOX reduz a cobertura sem ringing, sem modificar coordenadas do programa.
A espessura é quantizada na grade supersampled; traços podem ser recortados
pelas bordas do canvas. PNG RGBA transparente, hash e tamanho em bytes,
receita e parâmetros preservados. O uso de RAM cresce com size e
supersample; não reduz resolução automaticamente. Sem mapas de profundidade,
materiais, desenho livre, composição de camadas ou interface HTML nesta
etapa. Sem alterações nos geradores de treino e sem persistência.
Seis testes escritos, incluindo PNGs reais de todas as famílias, alfa,
suavização, determinismo e autenticação. Próximo: controles no estúdio
e composição reutilizável.

Validação nesta sessão: tentativa de checkout local bloqueada por resolução
DNS de github.com; testes Python não executados. Sem CI, deploy ou treino.

## Refinamento 1C.1 — composição não destrutiva

A7_FOUNDATION_COMPOSITION_V1: objeto com schema, size, supersample e
layers (lista não vazia, de trás para frente). Cada camada tem id único
(ASCII alfanumérico, hífen ou underscore, 1–64 caracteres), family,
program (Canvas original válido), style (fill/stroke/stroke_width da
prévia 1B), offset [dx,dy] em unidades normalizadas -1..1, opacity 0..1,
visible booleano. A posição é um deslocamento de desenho, não altera
os pontos originais; o recorte nas bordas é permitido e não modifica
o programa. Camadas ocultas também são validadas. Sem limite adicional
de quantidade de camadas além do orçamento HTTP já existente.

POST /api/v1/foundation-composition-preview autenticado recebe a
composição diretamente; GET capabilities anuncia foundation_composition.
A imagem intermediária de cada camada usa a mesma grade supersampled
do canvas. Aplica opacidade à camada inteira após preenchimento e
contorno, compõe source-over em RGBA, reduz o composto uma única vez.
Mantém o renderer 1B com o mesmo caminho sem deslocamento. Resolução
32–1024 e amostragem 1/2/4 explícitas, sem redução automática. Processa
uma camada por vez, mas imagens grandes ainda consomem RAM e o tempo
cresce com a quantidade de camadas. Resultado A7_FOUNDATION_COMPOSITION_PREVIEW_V1
inclui receita, SHA256 canônico, hashes dos programas por camada, PNG
original e alpha_bbox (limites em pixels, x1/y1 exclusivos, null se vazio).
Não há gravação, treino, aprovação ou promoção. Transformações gerais,
booleanas de caminhos livres e controles gráficos permanecem próximos passos.
Oito testes escritos para paridade de uma camada nas dez famílias,
ordem, alfa, deslocamento, clipping, grade comum, hashes, rejeição e API.
Checkout local bloqueado por DNS; testes Python ainda pendentes.

## Refinamento 1C.2 — editor de composição Flask

A seção Estúdio de geometria usa as APIs 1A e 1C.1, sem novo motor.
Controles numéricos das dez famílias, quantidade de vértices da polilinha,
adicionar/substituir geometria, seleção por ID, duplicar, remover e
reordenar de trás para frente. Propriedades de camada editadas mediante
Aplicar: ID, deslocamento, visibilidade, opacidade, cor RGBA e traço.
Os parâmetros da forma são rascunho explícito, não inferidos da geometria
selecionada. Substituir troca a geometria, preserva ID, offset, ordem,
visibilidade e opacidade; ao trocar entre forma aberta e fechada usa
estilo padrão compatível. O programa original pode ser inspecionado.
A prévia só é renderizada por solicitação explícita e usa as camadas
aplicadas, não os rascunhos. Alterações aplicadas invalidam downloads
anteriores. Importação de composição JSON valida no servidor antes
de substituir as camadas; PNG e JSON baixados correspondem à prévia
validada, com tamanho decodificado do PNG conferido no download.
Hashes do servidor não são recalculados no navegador. Estado em memória,
sem biblioteca, persistência automática ou novo acesso MCP. Limites
originais de geometria/HTTP continuam; transformações gerais e edição
por arraste ficam para próximos refinamentos. Sem execução de CI ou
homologação no navegador nesta sessão; a VPS fará a validação.

## Refinamento 2A — transformações afins não destrutivas

O kernel layer_transform de POST /api/v1/geometry-operation recebe
source.operation, source.parameters e source.current (matriz de seis
coeficientes). Reutiliza canvas_geometry.matrix/compose/determinant do
lote 002, sem alterar o gerador de dados. As oito operações afins são
anunciadas por geometry_authoring.layer_transform; parâmetros idênticos
ao kernel Canvas, incluindo pivô explícito e ângulos em radianos.
Exemplo de rotação:
```json
{"schema":"A7_GEOMETRY_OPERATION_V1","kernel":"layer_transform","source":{"operation":"rotate","parameters":{"angle":0.5,"pivot":[0.5,0.5]},"current":[1,0,0,1,0,0]}}
```

O resultado contém matrix (operação após a transformação atual),
operation_matrix e determinant. Campo opcional transform na camada
A7_FOUNDATION_COMPOSITION_V1: [a,b,c,d,e,f], x'=ax+cy+e, y'=bx+dy+f.
Ausência equivale à identidade; receitas antigas continuam válidas.
O offset anterior é aplicado depois da matriz, portanto o pivô pertence
ao espaço normalizado anterior ao offset. A espessura do traço permanece
em pixels finais, não escala com a geometria. Os pontos originais e hashes
dos programas são preservados; o hash da composição inclui a matriz.
Círculos/elipses e Bézier são transformados antes da tesselação, sem
redimensionamento de PNG; o limite de desvio de corda considera a
amplificação da matriz. Retângulos tornam-se quadriláteros quando
necessário. Mantém antialiasing e composição anteriores. Não é deformação
não linear nem booleana de caminhos. Recorte fora do canvas permitido.
Validação explícita de coeficientes finitos em [-64,64] e determinante
absoluto > 1e-10 para limitar coordenadas e custo de tesselação na
rasterização; rejeita, não reduz silenciosamente. Sem alterar corpus,
modelo, renderizador volumétrico ou CI. Oito testes de regressão escritos,
execução fica com a homologação VPS. Próximo: controles de operações,
pivôs, restauração de identidade e inspeção de matriz no editor Flask.

## Refinamento 2B — controles afins no editor Flask

O editor de camadas agora consulta as capacidades de layer_transform e
foundation_composition.transform e anuncia apenas operações compatíveis.
As oito operações são selecionáveis com campos numéricos para deslocamento,
ângulo, pivô, escalas, reflexão, cisalhamento, composição e inversão de
matrizes. Ângulos em radianos e coordenadas normalizadas antes do offset.
Aplicar envia a matriz atual e a operação ao kernel Python; o navegador
valida contrato e domínio da resposta antes de alterar a camada. A matriz
é não destrutiva, exibida integralmente com determinante e orientação.
Restaurar remove transform, mantendo programa, estilo, offset, opacidade,
ID e ordem. Duplicação, substituição de geometria, propriedades e importação
mantêm a matriz da camada, conforme a receita. Operações aplicadas invalidam
PNG/JSON antigos; renderização continua explícita. Não altera a espessura
dos traços. Não há arraste, desfazer geral ou prévia automática nesta etapa.
Rascunhos das propriedades não são aplicados por uma transformação.
Compatibilidade do frontend com servidor anterior: seção desabilitada
quando a capacidade não é anunciada; receitas antigas permanecem válidas.
Sem CI, deploy, treinamento ou execução de testes em navegador nesta sessão.

## Refinamento 3A — regiões retangulares exatas em camadas

O compositor aceita campo opcional region em uma camada rectangle:
```json
{"operation":"difference","b_rect_grid":[400,400,600,600]}
```
A região A vem do programa original rect (x,y,w,h), com os quatro
limites na grade 0..1000, sem arredondamento geométrico silencioso
(tolerância de 1e-9 na unidade da grade apenas para erro de float).
B usa limites inteiros explícitos. Reutiliza region_geometry.region
para union, intersection, difference e xor, sem acessar corpus ou
alterar o programa base. A partição não sobreposta é pintada uma vez;
arestas internas compartilhadas são canceladas antes de desenhar o
contorno, inclusive para cavidades e componentes separados. Resultado
vazio permitido; buracos mostram camadas inferiores. Transform e offset
atuam sobre a região resultante; traço em pixels finais, antialiasing
após composição. Não é operação booleana de caminhos curvos ou recorte
de imagens. Contrato antigo permanece válido sem region. Importação JSON
funciona pelo compositor existente, e o painel identifica a região e
bloqueia a substituição direta de sua base até haver controles dedicados.
Oito testes escritos; execução fica com a VPS. Sem CI, deploy ou treino.

## Refinamento 3B — edição de regiões no Flask

O kernel layer_region (POST geometry-operation) recebe source.program
e source.region, valida o retângulo base pelo contrato original e usa
a mesma partição exata do compositor. Retorna A na grade, células, área
em unidades de grade ao quadrado, arestas de fronteira e hash do programa.
Não renderiza nem grava. A interface anuncia operações somente quando
as capacidades da inspeção e composição são compatíveis. Selecionar uma
camada retangular, editar os quatro limites inteiros de B, escolher
união/interseção/diferença/XOR e aplicar após validação do servidor.
O resultado vazio é permitido. Remover região restaura o retângulo base;
não altera estilo, matriz, offset ou programa. Substituir geometria
exige remover a região primeiro. A prévia e os downloads anteriores são
invalidados; o usuário solicita nova renderização. Sem arredondamento
silencioso, operações curvas, CI, deploy ou treino nesta etapa.

## Refinamento 3C.1 — booleanas de formas fechadas

Campo opcional shape_boolean de uma camada fechada (rectangle, triangle,
regular_polygon, circle, ellipse): {"operation":"difference","operand":
{"family":"ellipse","program":<programa Canvas válido>}}. As quatro operações
do lote 003 são suportadas, com a mesma semântica de conjuntos, mas por
um novo adaptador de cobertura, não pelo particionador retangular exato.
A e B usam o mesmo espaço local anterior à matriz e ao offset da camada.
Não combina region e shape_boolean na mesma camada. O programa original
e o operando B são preservados na receita; a pintura é aplicada somente
ao resultado. A pertinência é calculada analiticamente (elipses/círculos
e retângulos) ou por paridade de cruzamentos (polígonos) na grade comum
supersampled. Usa a inversa da matriz, sem redimensionar PNG.
O contorno é traçado sobre as transições de cobertura, inclusive cavidades;
padding evita criar contornos artificiais na borda do canvas. A geometria
de saída e contornos são aproximados pela amostragem, não são caminhos
vetoriais booleanos exatos; contatos e detalhes subpixel podem desaparecer
ou ocupar uma amostra. O contorno é quantizado e pode diferir do renderer
de forma isolada. A resolução e supersampling não são reduzidos
automaticamente. NumPy calcula em blocos de 64 linhas; o padding para
traços largos aumenta memória e tempo. Sem novas dependências. A API e
importação JSON aceitam a operação; a interface identifica essas camadas
e evita substituição de base ou aplicação de região retangular conflitante.
Controles dedicados de B e remoção de shape_boolean ficam para 3C.2.
Sete testes escritos; execução pendente na VPS. Sem CI, deploy ou treino.

## Refinamento 3C.2 — editor de booleanas fechadas

O kernel layer_shape_boolean recebe source.family, source.program e
source.shape_boolean. Valida A e B com o contrato original e retorna a
operação e os hashes dos programas; não rasteriza nem estima área.
O editor permite construir B por parâmetros das cinco famílias fechadas
ou reutilizar B já aplicado, inclusive de receitas importadas. Reutilizar
mantém o programa exato sem tentar inferir seus parâmetros. A operação
somente é alterada depois de validar no servidor. Remover restaura a base;
matriz, offset, pintura e ID são preservados. Região retangular exata e
shape_boolean continuam mutuamente exclusivas. Renderização explícita e
exportação preservam a receita. Não é solver vetorial exato, nem editor
de caminhos livres. Dois testes de inspeção e extensão do teste de HTML
preparados; validação funcional na VPS. Sem CI ou deploy.

## Refinamento 4A.1 — extrusão nativa de formas fechadas

Kernel foundation_extrusion em POST geometry-operation. Source contém
family, program, transform [a,b,c,d,e,f], offset [dx,dy], thickness
(0 < valor <= 10), curve_segments (8..128 para círculo/elipse, null para
polígonos), color RGB8 e camera nativa explícita (elevation/span/target).
Reutiliza o validador dos fundamentos e mesh/polygonSolid do motor
volumétrico, sem alterar o motor existente. A matriz e o deslocamento
atuam antes da passagem do canvas para o plano vertical XZ:
X=x-.5, Z=.5-y, Y=0. Extrusão centrada no eixo Y, em unidades de malha.
Círculos e elipses usam polígono inscrito com número explícito de
segmentos; não reduz resolução automaticamente. Retângulos, triângulos
e polígonos preservam todos os vértices. Não realiza clipping do canvas;
os limites nativos da malha são validados. Retorna receita A7_VOLUMETRIC_V1,
hashes, área da seção poligonal, volume e contagens de vértices, arestas
e triângulos, verificando incidência de duas faces por aresta e contagens
esperadas do prisma. Não confundir essa verificação com homologação visual.
Sem contornos, transparência, cavidades, booleanas ou caminhos abertos
nesta etapa; requer cor sólida explícita, não importa implicitamente estilo.
Sem gravação ou renderização; a próxima etapa conecta a projeção real
e os controles do estúdio. Cinco testes unittest preparados, execução
pendente na VPS. Sem CI, deploy, treino ou promoção.

## Refinamento 4A.2 — projeção da extrusão no Flask

POST /api/v1/foundation-extrusion-preview recebe source do kernel 4A.1,
size 32..1024 e supersample 1/2/3; size*supersample <= 1536, limite
nativo, sem reduzir resolução. Valida a extrusão e renderiza a mesma
malha nas quatro direções com iluminação nativa e z-buffer. Atlas RGBA
2x2: sul/leste na primeira linha, norte/oeste na segunda. Recibo contém
pedido, receita volumétrica, métricas, hash e bytes do PNG, retângulos
dos quadros e bbox alfa (aviso se vazio ou toca a borda; não prova
clipping nem aprovação). Nenhuma gravação. No estúdio, selecione
uma forma fechada simples e informe profundidade, segmentos, cor opaca,
elevação, campo, alvo da câmera, resolução e suavização. A cor inicial
vem do RGB do preenchimento quando disponível; a cor escolhida é
explícita e não altera pintura 2D. Extruda apenas a peça selecionada,
sem contorno, opacidade, visibilidade, outras camadas, booleanas ou
cavidades. A matriz/offset já aplicados são incluídos; rascunhos não.
Downloads de atlas, receita nativa e pedido reproduzível são invalidados
quando a camada ou os controles mudam. Sem promoção. Três testes de API
e raster escritos, execução pendente na VPS. Sem CI ou deploy.

## Refinamento 4B.1 — extrusão de regiões retangulares exatas

Source de foundation_extrusion aceita region opcional (rectangle,
curve_segments null), com a mesma operação e b_rect_grid do compositor.
A partição exata é convertida em regionPrism no contrato volumétrico:
cellsGrid, canvasTransform, canvasOffset e thickness, além de id,
kind e material. Faces dos dois planos compartilham os vértices da
partição; paredes são geradas somente nas arestas expostas, incluindo
cavidades. Não há sólidos sobrepostos nem paredes internas entre células.
Reflexões corrigem orientação da malha. Área em unidades de malha usa
área da grade e determinante da matriz. Valida incidência dirigida das
arestas, limites nativos e tolerância de triângulos do rasterizador.
Regiões vazias, contatos somente por vértice e partições não conformes
são rejeitados explicitamente; sem redução automática. Componentes
desconectados sem contato são aceitos. Somente regiões provenientes de
dois retângulos (até nove células e quatro linhas por eixo).
A capacidade supportsExactRectangularRegions distingue este caso
de booleanas gerais, que permanecem não suportadas. API de prévia
4A.2 aceita a nova fonte, mantém atlas/receita/recibo. regionPrism
é extensão aditiva do motor nativo deste repositório para prévia estática;
rigs não são suportados, nem compatibilidade com consumidores externos
foi homologada. Controles Flask de recortes, extrusão curva e composição
de várias peças ficam para próximos refinamentos. Cinco testes escritos,
não executados; sem CI, deploy, treinamento ou promoção.

## Refinamento 4B.2 — recortes volumétricos no estúdio Flask

O painel habilita extrusão de uma região retangular aplicada quando
foundation_extrusion anuncia supportsExactRectangularRegions e region
em optionalSourceFields. Servidores antigos continuam permitindo
formas simples, sem habilitar regiões por engano. O pedido preserva
a operação e os limites de B junto à geometria base, matriz, offset,
profundidade, cor e câmera. A resposta precisa conter regionPrism
para região ou polygonSolid para forma simples; área, volume e
contagens válidas são conferidos. A prévia e downloads são os mesmos
da etapa 4A.2 (atlas PNG, receita de malha nativa e pedido reproduzível).
O editor informa que as cavidades atravessam toda a profundidade e
que regiões vazias ou contatos por vértice são rejeitados. Alterações
aplicadas invalidam o recibo anterior, sem alterar o programa 2D.
Ainda não há extrusão booleana curva, rig, união volumétrica ou
composição de múltiplas peças. Não é exportação OBJ. Teste autenticado
de prévia e replay escrito, validação funcional pendente na VPS.
Sem CI ou deploy.

## Refinamento 4B.3 — extrusão amostrada de booleanas fechadas

Source aceita shape_boolean e mesh_resolution juntos (16,32,64,128),
com curve_segments null; não pode combinar region exata. Mantém as cinco
famílias fechadas e as quatro operações de conjuntos. A malha nasce
de testes analíticos de pertinência no espaço local normalizado, sem
usar PNG ou a resolução da prévia. Cada célula ocupada gera tampas
conformes; somente arestas expostas geram paredes, inclusive furos.
Reutiliza a extrusão compartilhada e valida incidência dirigida,
limites e degenerescência; resultado vazio ou contato somente por
vértice é rejeitado, sem reparo automático. Curvas e área são
aproximadas pela grade, com degraus e perda possível de detalhes
subcélula; não é triangulação vetorial exata. A transformação e offset
ocorrem depois da amostragem, com correção de orientação na reflexão.
Nova peça nativa booleanPrism guarda família, programas, operação,
meshResolution, canvasTransform, canvasOffset e thickness. O limite
conservador de 12*N*N triângulos por peça entra no orçamento existente
de 300000, sem reduzir resolução. Rigs e consumidores externos não
homologados. O atlas estático existente recebe o novo source sem
alterar sua API. A capacidade supportsSampledShapeBooleans indica
suporte; supportsBooleanRegions continua false para não anunciar
booleanas vetoriais gerais e manter o cliente antigo compatível.
Controles Flask específicos ficam para 4B.4. Seis testes escritos,
execução pendente na VPS; sem CI, deploy, treinamento ou promoção.

## Refinamento 4B.4 — booleanas volumétricas no editor

A extrusão de shape_boolean fica disponível somente quando o servidor
anuncia supportsSampledShapeBooleans, os dois campos opcionais e
resoluções compatíveis. A grade local 16/32/64/128 é escolhida
explicitamente (preferência inicial 32), independente da resolução do
atlas. O pedido preserva A, B, operação, matriz e deslocamento,
com curve_segments null. O controle de segmentos simples fica
desabilitado. A resposta deve conter booleanPrism, mesma resolução,
programas e operação, com seção aproximada declarada. O resumo
identifica a aproximação e a grade. Alterações invalidam a prévia;
downloads PNG, receita nativa e pedido reproduzível permanecem
disponíveis. Servidores antigos continuam aceitando as formas simples
e regiões exatas previamente suportadas. Sem reparo de topologia,
redução automática, composição volumétrica de múltiplas peças, rig
ou homologação externa. Teste autenticado preparado; execução
funcional pendente na VPS. Sem CI, deploy ou treinamento.

## Refinamento 4C.1 — composição volumétrica de peças

POST /api/v1/foundation-assembly-preview recebe source com contract
A7_FOUNDATION_ASSEMBLY_V1, camera nativa compartilhada e parts.
Cada entrada tem id ASCII identificador (até 64 caracteres), depth_center
e source do kernel de extrusão sem camera. A espessura, material RGB,
programas, matriz, offset e opção de região/booleana são independentes.
O eixo Y posiciona o centro da espessura, com |depth_center|+thickness/2
<=20. polygonSolid usa center nativo; regionPrism e booleanPrism passam
a aceitar depthCenter opcional, zero se ausente. Os limites do motor
de 256 peças e 300000 triângulos são verificados antes de extrudar:
limite superior conservador 508 por polígono, 108 por região e 12*N*N
por booleana amostrada. Não há redução automática. Cada peça mantém
ID, material e sua própria malha fechada. Todas usam a mesma câmera,
z-buffer e iluminação; não é colagem de PNGs. O recibo inclui hashes,
métricas por peça, limites XYZ, quantidade de triângulos e soma dos
volumes individuais (não volume da união; sobreposições contam duas
vezes). Não valida colisão, encaixe ou manifold global e não faz CSG.
A prévia reutiliza o atlas nativo de quatro direções, com pedido e
receita reproduzíveis; não grava nem promove. Controle Flask de montagem
fica para 4C.2. Seis testes preparados; sem execução de CI ou deploy.

## Refinamento 4C.2 — montagem volumétrica no Flask

Adicionar copia explicitamente a camada aplicada e parâmetros de extrusão,
sem câmera individual. Substituir mantém ID e centro Y da peça, mas
captura novamente geometria, cor, espessura e resolução. Aplicar
propriedades altera ID, espessura, cor e centro Y somente na montagem.
A câmera compartilhada é independente. O pedido preserva todas as
receitas; verifica orçamento conservador e limite HTTP antes de enviar.
O recibo confere IDs, tipos, profundidade, espessura, material e contagens.
Exporta atlas PNG, receita nativa e pedido reproduzível. Cópias em memória,
sem sincronização com a origem, importação de montagem ou persistência.
Sem fusão de sólidos ou validação de colisão; renderiza propriedades
aplicadas. Sem CI, deploy ou alterações na IA.

## Refinamento 4C.3 — recuperação de montagens

O rascunho usa o mesmo pedido versionado de foundation-assembly-preview,
com peças aplicadas, câmera, size e supersample. Pode ser salvo
explicitamente no localStorage (uma cópia por prefixo da API, confirmação
para sobrescrever) ou baixado em JSON compacto sem renderizar. Não armazena
tokens, PNGs ou informações de treinamento; não é armazenamento na VPS
nem sincronização entre dispositivos. Não há salvamento automático.
Importar aceita pedido reproduzível ou rascunho, não a malha nativa isolada.
Arquivo/texto e recuperação local usam o mesmo endpoint, com limite de
1 MiB, bloqueio de concorrência e validação integral da resposta. Somente
depois de obter recibo válido e peças compatíveis com o editor substitui
a montagem, câmera e resolução; falhas de validação conservam montagem
e prévia anteriores. A composição 2D permanece independente.
Sem aprovação automática, mudanças de banco, CI, deploy ou treinamento.

## Refinamento 4D.1 — aparência nativa nas montagens

A fonte A7_FOUNDATION_ASSEMBLY_V1 aceita lighting opcional no nível
da cena e material_profile opcional em cada entrada de parts (fora
de source). Ambos seguem o contrato nativo, com validação antes de
construir malhas. Os perfis são associados aos materiais surface_N,
não ao ID textual da peça. Sem campos novos, o comportamento anterior
é preservado. Iluminação direcional, ambiente, difusa, especular e
sombras são explícitas. Perfis incluem rugosidade, metalicidade, emissão,
saturação, textura procedural, frequência, contraste, rim, níveis
tonais, escurecimento em sombra e musgo para pedra. O atlas compartilha
um ShadowMap ortográfico nativo de 192 px entre as quatro vistas,
sem mudar o algoritmo de iluminação ou a geometria. A iluminação é
aproximada, não PBR completo, e as superfícies continuam opacas.
A receita e o pedido preservam os parâmetros e hashes. Os controles
visuais seguem em 4D.2; por enquanto o importador Flask rejeita pedidos
com aparência explícita para não descartar parâmetros silenciosamente.
Seis testes preparados, não executados nesta sessão. Sem CI, deploy,
treinamento, dependências novas ou promoção.

## Refinamento 4D.2 — controles de aparência

O estúdio negocia os campos nativos de aparência e permite aplicar
iluminação compartilhada e perfil por peça. Campos vazios herdam
o padrão, e a opção de perfil explícito diferencia objeto vazio de
campo ausente. Todos os parâmetros anunciados podem ser editados,
incluindo musgo e níveis tonais; as regras de intervalo e dependência
são conferidas no cliente e novamente no servidor ao renderizar.
Alterar geometria ou ID preserva o perfil, e limpar a montagem
remove também a iluminação. O pedido, rascunho local, importação
e exportação preservam iluminação e perfis parciais. O recibo confere
a correspondência dos perfis surface_N e a iluminação. Servidores
antigos não habilitam controles e não recebem configurações que não
suportam. A aparência é aplicada explicitamente antes de renderizar.
Sem alteração de malha, PBR completo, CI, deploy ou treinamento.

## Refinamento 4D.3 — comparação controlada de acabamento

POST /api/v1/foundation-appearance-comparison recebe o mesmo pedido
da prévia de montagem. Valida a cena, gera uma malha compartilhada,
renderiza dois atlas RGBA com câmera e RGB base iguais. O baseline
remove apenas lighting e materialProfiles; a variante aplicada é a
prévia normal. Alpha deve ser idêntico em todos os pixels, inclusive
bordas suavizadas; divergência invalida a comparação. Métricas
globais e por direção: quantidade de pixels totalmente opacos,
quantidade e fração com RGB alterado, diferença absoluta média
por canal (0..255), luminância média ponderada no espaço sRGB
(0..255, não luminância física). Sem pixels opacos, métricas de
diferença retornam null. Não mede qualidade artística, nem usa
referências de validação/teste. O Flask mostra atlas lado a lado,
confere recibos, exporta relatório JSON com hashes e pedido, e
invalida a comparação ao alterar propriedades aplicadas.
Não há promoção, alteração de geometria ou persistência no servidor.
Cinco testes escritos; validação funcional pendente na VPS.

## Refinamento 4D.4 — presets de aparência

Catálogo A7_FOUNDATION_APPEARANCE_PRESETS_V1 anunciado em
foundation_assembly.presets. Seis opções de iluminação e oito de material,
originais e validadas pelo contrato nativo. Cada item tem id, label e values.
Aplicar um preset substitui apenas a aparência correspondente (cena ou
peça selecionada), sem modificar RGB base, câmera, geometria ou outras
peças. Os campos permanecem editáveis; o pedido guarda somente valores
expandidos, nunca dependência do ID do preset. Rascunhos e comparação 4D.3
continuam usando o mesmo contrato. Cliente sem catálogo compatível mantém
a edição manual. Não aplica ao selecionar, não renderiza automaticamente.
Luz nativa não tem temperatura de cor; emissão não ilumina outras peças.
Presets são pontos de partida, não resultados artísticos homologados.
Sem persistência de presets personalizados nesta etapa.
Três testes Python escritos, execução pendente na VPS; sem CI/deploy.

## Refinamento 4D.5 — biblioteca pessoal de acabamentos

A7_FOUNDATION_APPEARANCE_LIBRARY_V1 é um documento local com contract,
lighting e material. Cada lista contém até 64 registros id (custom_N),
label e values expandidos. Salvar copia apenas a aparência explicitamente
aplicada, não campos ainda não aplicados, cor base, malha, imagens ou
credenciais. Nomes duplicados (Unicode NFC, sem distinção de maiúsculas)
exigem confirmação de substituição. Aplicar reusa o caminho de presets
e não depende do registro depois da aplicação. Excluir não altera assets.
O armazenamento local usa chave separada por prefixo da API; não há
sincronização ou persistência na VPS. Exportação JSON é portátil; importação
valida toda a biblioteca antes de substituir com confirmação, com limite de
256 KiB. Catálogo embutido permanece intacto. Valida campos e tipos pelo
mesmo verificador de presets; a API nativa revalida a aparência ao renderizar.
Erros de leitura não reinicializam silenciosamente dados locais.
Sem alteração do motor, CI, deploy ou treinamento.

## Refinamento 4E.1 — chanfro geométrico convexo

Extrusão e montagem aceitam bevel opcional (largura em unidades de mundo,
após transformação afim, maior que zero e menor que metade da espessura).
polygonSolid preserva o caminho anterior quando ausente. Para contorno
estritamente convexo, as duas tampas recebem um inset de largura uniforme
por interseção dos semiplanos deslocados. Quatro anéis formam duas bordas
a 45 graus e uma faixa central com contorno original. Rejeita contorno
côncavo, colinearidade, colapso de inset ou largura excessiva, sem reparo
ou redução automática. Não suporta regionPrism/booleanPrism nesta etapa.
Malha de n vértices de contorno: 4n vértices, 8n-4 triângulos,
incidência fechada e orientação oposta por aresta. section_area é a
seção externa; volume é soma assinada de tetraedros da malha, não volume
do prisma envolvente. Orçamento conservador: 1020 triângulos por peça
chanfrada, respeitando 300 mil totais da montagem e o orçamento nativo.
API existente, compatibilidade de importação/recibo e rascunho mantida.
O editor preserva e identifica bevel importado, mas o controle visual
de largura fica para 4E.2. Não altera iluminação ou geometria antiga.
Cinco testes escritos; execução pendente na VPS. Sem CI/deploy/treino.

## Refinamento 4E.2 — chanfros no editor

Campos de largura opcionais na extrusão e na peça da montagem.
Vazio omite bevel (ou remove o parâmetro ao aplicar propriedades da peça).
Largura positiva, estritamente menor que metade da espessura, em unidades
de mundo após transformação. O controle exige capacidade anunciada
convex_equal_width_chamfer e não aparece para regiões/booleanas.
O servidor ainda verifica convexidade e colapso do inset; não reduz largura
automaticamente. Copiar a camada inclui a largura da extrusão, editar
uma peça afeta apenas sua cópia e conserva o perfil de material.
O recibo verifica largura, modo, topologia e volume menor que o prisma
original; a montagem conserva o orçamento de 1020 triângulos por peça
chanfrada. Rascunhos e importação preservam os valores explícitos.
Se o servidor não suporta chanfro importado, não descarta a configuração.
A comparação de aparência mantém a geometria chanfrada nas duas variantes.
Sem alteração do motor, CI, deploy ou treino. Validação funcional na VPS pendente.

## Refinamento 4E.3 — transições curvas nas bordas

bevel_segments opcional (inteiro 2..8, exige bevel) seleciona o
perfil circular convexo amostrado; na receita nativa bevelSegments.
A ausência preserva o chanfro de um segmento e seus hashes.
Entre a tampa recuada e a seção externa, amostras de quarto de círculo
interpolam o inset e a profundidade; o perfil é simétrico nas tampas.
Nos cantos do contorno o inset continua mitrado, não é arredondamento
de todas as arestas 3D. Normais continuam por face, sem suavização
analítica. Para s segmentos e n vértices, 2(s+1)n vértices,
4(s+1)n-4 triângulos e orçamento conservador 512(s+1)-4 por peça.
Máximo 4604 por peça, respeitando o orçamento agregado existente.
Valida orientação, volume real e domínio convexo sem reduzir parâmetros.
Receitas importadas são preservadas no Flask, inclusive ao editar largura;
remover bevel remove também bevel_segments. Controle de segmentos fica
para 4E.4. Sem alterações no renderizador de materiais, CI ou deploy.
Cinco testes Python preparados, execução pendente na VPS.

## Refinamento 4E.4 — controle de perfil de borda

Seletores de perfil reto (1 segmento implícito) ou circular aproximado
(2..8) na extrusão e em cada peça. Disponíveis apenas quando o servidor
anuncia a capacidade e a geometria admite chanfro. Largura vazia omite
os dois parâmetros; modo reto omite bevel_segments, preservando o
contrato anterior. A interface mostra o orçamento conservador por peça,
sem reduzir a resolução automaticamente. A montagem guarda a escolha
aplicada e os rascunhos/recibos continuam verificando os parâmetros
explícitos. Servidor antigo não descarta arredondamento importado
ou aplicado. Alterações de extrusão invalidam a prévia individual;
na montagem são efetivas somente ao aplicar propriedades.
O ganho de suavidade é geométrico, por subdivisão; normais permanecem
por face, cantos mitrados e domínio estritamente convexo.
A suavização de normais será tratada separadamente para não alterar
renders anteriores. Sem CI, deploy ou treinamento.

## Refinamento 4E.5 — normais suavizadas nas bordas curvas

Opt-in smooth_normals: true exige bevel_segments (2..8); na receita
nativa smoothNormals: true. Ausente mantém normais por face e hashes
anteriores. Normais analíticas do perfil circular são calculadas por
canto de triângulo a partir da normal da tampa e da lateral central;
interpolação baricêntrica normalizada por pixel. Não mistura normais
entre arestas do contorno, peças ou materiais. A faixa central e tampas
permanecem planas. Geometria, profundidade, alpha, orçamento e mapa de
sombras não mudam; o viés de sombra usa normal geométrica. A aparência
pode mudar brilho e textura orientada pela normal. Custo de CPU por pixel
aumenta, sem benchmark nesta etapa. Não suporta rig nesta modalidade;
OBJ permanece geométrico sem exportação de normais analíticas.
Checkbox no Flask para extrusão e montagem, habilitado apenas no perfil
curvo; remover largura ou escolher reto remove a opção. Servidor antigo
não descarta configuração aplicada. Comparação de materiais preserva
a escolha de normais nas duas variantes, pois compara iluminação e
perfis, não suavização. Cinco testes Python preparados, validação VPS
pendente. Sem CI, deploy, treino ou alteração de corpus.

## Refinamento 4E.6 — microrrelevo procedural de superfície

Perfil de material opcional: reliefPattern (grooves ou hammered),
reliefStrength (0..0.5), reliefFrequency (0.1..100), os três juntos.
O campo de altura analítico de fase fixa em coordenadas de mundo tem
gradiente limitado a norma 1; sua projeção tangente perturba a normal
de sombreamento, seguida de normalização. A intensidade limita a inclinação,
a frequência controla a escala visual em radianos por unidade de mundo.
Combina com normais curvas, texturas, materiais e iluminação existentes.
Não desloca vértices, não cria cavidades físicas, não altera profundidade,
alpha, colisão, mapa de sombras ou orçamento de triângulos. O viés de
sombra continua geométrico. Intensidade zero conserva pixels anteriores;
campos ausentes conservam receitas antigas. A textura de musgo pode
reagir à normal perturbada. Não exporta bump para OBJ/MTL.
Editor Flask anuncia campos pelo contrato de capacidades, aceita servidor
legado para materiais antigos e bloqueia descarte de relevo aplicado.
Biblioteca e presets usam valores expandidos; receitas e comparação
existentes preservam parâmetros. O custo por pixel pode aumentar.
Cinco testes Python preparados, execução pendente na VPS.
Relevo geométrico real permanece uma etapa separada. Sem CI/deploy/treino.
