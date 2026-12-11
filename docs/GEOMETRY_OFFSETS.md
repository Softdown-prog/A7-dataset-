# Lote 012 — offsets ortogonais exatos (V0.9.11)

Contratos A7_OFFSET_REQUEST_V1, A7_OFFSET_CORPUS_V1, A7_OFFSET_SAMPLE_V1 e A7_ORTHOGONAL_OFFSET_V1. Entrada: operação expand/contract, retângulos inteiros do lote 011, grade 1000 e raio inteiro 1–100. Sem família, contorno do alvo ou medidas na entrada.

O kernel é um quadrado alinhado aos eixos, equivalente à métrica de Chebyshev (L-infinito). Expansão é soma de Minkowski com o quadrado; contração é erosão da união, calculada expandindo o complemento e tomando novamente o complemento. NÃO erodir cada retângulo separadamente: isso cria fendas falsas nas junções. O exterior do canvas é vazio; expansão que ultrapassaria o canvas é rejeitada, contração considera o exterior. Coordenadas de bordas determinam células analíticas, sem raster/pixels. A fronteira é orientada, simplificada, com anéis externos e cavidades e fill_rule nonzero; área inteira exata e perímetro por anel. Resultado vazio permitido; restos de área zero descartados. Pinças de ponto são rejeitadas no domínio inicial e no resultado. Não há offset euclidiano com cantos arredondados, curva Bézier, polígono diagonal, espessura de traço centrado, física ou render; não equivale ao offset geral de bibliotecas externas.

Dez cenários: expansão/contração de retângulo, expansão de L, contração de cruz, união de ilhas, separação de ligação fina, desaparecimento, preenchimento de cavidade, ampliação e redução de cavidade. Topologias analíticas originais, com parâmetros de escala, raio e translação. 1000 exemplos planejados, 800 treino (12001–12004), 200 validação (12901), 20/família/grupo. Protocolo intra-domínio por seed, hash de registros e entrada, replay por split, deduplicação exata. Testes previstos: oráculo discreto independente de ocupação em células unitárias para layouts pequenos, áreas retangulares, fronteira do canvas, degeneração, extremos de parâmetros, ordem de operandos, replay e adulteração. O oráculo de teste discreto não é o gerador.

Aplicações futuras: bordas e recortes de escudos, placas de armadura, roupas esquemáticas, molduras, máscaras e regiões livres; não são receitas artísticas finais. Continuação conceitual do estudo Skia PathOps documentado no lote 011; implementação própria, sem código externo ou dependência nova.

```sh
python -m unittest discover -s tests -p test_geometry_offsets.py -v
python -m workers.pool run --plan workers/plans/curriculum-012.json --output out/curriculum-012
python -m workers.pool status --output out/curriculum-012 --verify
```

Workflow somente manual, Python 3.11 CPU/stdlib. Sem execução de CI solicitada, sem alteração VPS, sem treino. Total 12000 planejados; 6000 confirmados antes, 007–012 aguardam geração e validação. Próximo lote 013: interseções de curvas (domínio delimitado e tolerâncias explícitas).
