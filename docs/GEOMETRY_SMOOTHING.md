# Lote 015 — suavização seletiva de silhuetas (V0.9.14)

A7_SMOOTH_CONTOUR_REQUEST_V1, A7_SMOOTH_CONTOUR_CORPUS_V1, A7_SMOOTH_CONTOUR_SAMPLE_V1, A7_SELECTIVE_QUADRATIC_SMOOTHING_V1. Python 3.11 stdlib, implementação original. Entrada: polígono simples de 3–32 vértices inteiros (grade 1000000, sentido horário em Y para baixo), sem colinearidade em vértices e sem auto-interseções; trim inteiro 0–4 em dezesseis avos por vértice. Zero preserva canto agudo. Cada curva quadrática começa e termina nos pontos recuados sobre os segmentos incidentes, com controle no vértice original. O recuo máximo preserva ao menos metade de cada aresta. Tangência geométrica G1, não continuidade paramétrica C1 nem curvatura C2.

O triângulo dos controles limita a curva por fecho convexo. Verificação racional exata rejeita triângulos que se tocam ou se sobrepõem entre si ou com arestas não incidentes. Cantos convexos e côncavos suportados neste domínio; não é solver geral de splines, offsets, suavização de curvas arbitrárias ou união Bézier. Um canto côncavo pode aumentar a área. Redução assinada por canto = orient(entrada,vértice,saída)/6. Área final = área original menos soma assinada. Alvo: pontos e áreas racionais, classificação e comandos Canvas normalizados, não raster.

Dez famílias esquemáticas: seixo, folha, escudo, lâmina, chifre, bota, asa, garra, tecido e placa orgânica. Escalas e translação variáveis, recuos independentes; pontas semânticas selecionadas no input. Não são assets finais nem prova de cobertura Terrania. 1000 exemplos planejados (800 treino, seeds 15001–15004; 200 validação, 15901), intra-domínio. Hashes, replay, deduplicação exata, sem acesso ao teste oficial nem aprovação artística/de treino. Testes escritos: área convexa/côncava, cantos preservados, rejeições, tangência, integração independente dos comandos, replay e adulteração. Pré-checagem geométrica em JavaScript das dez formas no recuo máximo gerado, não substitui testes Python; correção de vértice colinear da garra antes do commit.

```sh
python -m unittest discover -s tests -p test_geometry_smoothing.py -v
python -m workers.pool run --plan workers/plans/curriculum-015.json --output out/curriculum-015
python -m workers.pool status --output out/curriculum-015 --verify
```

Workflow somente manual. Total 15000 planejados, 6000 confirmados anteriormente; lotes 007–015 aguardam geração e validação. Próximo: auditoria de cobertura Terrania e planejamento de shards, com prioridade à validação dos lotes pendentes. Sem alterar VPS ou treinadores.
