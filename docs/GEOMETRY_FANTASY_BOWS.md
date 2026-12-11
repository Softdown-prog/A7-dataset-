# Lote 016 — ícones geométricos de arcos de fantasia (V0.9.15)

A7_FANTASY_BOW_REQUEST_V1 / A7_FANTASY_BOW_CORPUS_V1 / A7_FANTASY_BOW_SAMPLE_V1 / A7_FANTASY_BOW_ICON_V1. Especialização de geometria visual para jogos; não é projeto físico, construção funcional, balística ou simulação de arma. Coordenadas abstratas normalizadas, sem unidades reais, propriedades mecânicas ou instruções de fabricação.

Onze rótulos correspondem ao inventário Terrania V1 (hunting, horn, yew, bone, ember, thorn, boreal, sun, moon, storm, astral). São propostas originais de perfis de ícones, não reprodução dos sprites, nomes de materiais físicos ou aprovação de identidade. Controles de quatro pontos para metade da fita cúbica, eixo Y afim, reflexão horizontal, fita de espessura horizontal constante (não offset normal), âncoras de empunhadura e pontas, linha decorativa da corda separada. A desigualdade estrita dos controles interiores em relação ao extremo prova ausência de cruzamento da linha com o interior da fita. Área exata da fita = altura total × largura. As curvas são preservadas em comandos Canvas. Sem raster, textura, cor, ornamento, volume, animação, curvatura variável de espessura, física ou homologação de sprites. Todos os perfis têm mesma topologia básica; diferenças de silhueta não são onze topologias independentes. A ponta é deslocada para garantir separação da linha, limitando fidelidade à referência.

1100 exemplos planejados: 880 treino (16001–16004), 220 validação (16901), 20 por família/grupo. Protocolo seed_group_in_domain, sem teste oficial, hashes, replay por split, deduplicação exata. Testes escritos: área, pontos de encaixe, simetria, amostragem de separação, rejeições, adulteração. Checagem aritmética prévia dos limites dos onze perfis; não execução Python.

```sh
python -m unittest discover -s tests -p test_geometry_fantasy_bows.py -v
python -m workers.pool run --plan workers/plans/curriculum-016.json --output out/curriculum-016
python -m workers.pool status --output out/curriculum-016 --verify
```

Workflow manual, Python 3.11 CPU/stdlib. Não iniciar treino/CI, nem alterar Terrania, Asset Forge ou VPS. Currículo acumulado: 16100 exemplos planejados, 6000 confirmados anteriormente; lotes 007–016 aguardam geração e validação. Inventário V1 permanece imutável como baseline, acompanhamento deste lote em TERRANIA_COVERAGE.md. Próximo: ícones de flechas e acessórios de encaixe visuais.
