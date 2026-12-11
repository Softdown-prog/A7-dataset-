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
