# Lote 010 — composições com restrições (V0.9.9)

A7_COMPOSITION_REQUEST_V1, A7_COMPOSITION_CORPUS_V1, A7_COMPOSITION_SAMPLE_V1, A7_CONSTRAINED_SCENE_V1. Dez famílias originais: gate, bridge, market, watchtower, dock, camp, forge, storage, equipment_rack, garden. São esquemas de elevação planar, não mapas jogáveis, nem reutilização de assets do Terrania.

Entrada: família e seis parâmetros (largura/altura, centro X/Y, deformação monotônica horizontal/vertical). Transformação aplicada a todos os vértices, preservando ordem de eixos, âncoras de bordas horizontais/verticais e simetria horizontal quando declarada. Alvo: partes retangulares/triangulares com grupo semântico, programa Canvas 2D fechado, ordem de camadas; relações de contato vertical (support), lateral (touch), contenção de detalhes (inside), reflexão (mirror). Zonas retangulares livres verificadas conservadoramente contra caixas delimitadoras de todas as partes. Grafo de contatos conectado, independente de reflexão. Não provar estabilidade estrutural, colisão global, navegação, oclusão, união booleana, profundidade, acabamento, render ou qualidade artística. Variações são deformações de dez topologias fixas, não mil topologias distintas.

1000 exemplos planejados, 800 train (10001–10004), 200 validation (10901), 20 por família/grupo. Protocolo intra-domínio, seeds disjuntas, hashes, deduplicação exata de entrada e registro e verificação independente de cada split. Testes previstos de todas as famílias e 64 cantos dos parâmetros, fechamento, contatos, reflexão, zonas livres, replay, adulteração e isolamento.

```sh
python -m unittest discover -s tests -p test_geometry_composition.py -v
python -m workers.pool run --plan workers/plans/curriculum-010.json --output out/curriculum-010
python -m workers.pool status --output out/curriculum-010 --verify
```

Python 3.11 CPU/stdlib. Workflow somente manual, sem execução solicitada. Total inicial implementado: capacidade planejada 10 mil em dez lotes; somente 6000 confirmados em recibos prévios, 007–010 aguardam geração e testes. Próxima fase: [escala progressiva](DATASET_SCALE.md). Não alterar treinadores, VPS, modelos ou assets.
