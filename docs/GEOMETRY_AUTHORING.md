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
