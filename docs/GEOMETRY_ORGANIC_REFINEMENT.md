# Refinamento orgânico V2 — lotes 007 e 008

Primeira rodada dirigida a monstros e vegetação. O módulo geometry_organic_branches acrescenta uma primitiva reutilizável: tubo de eixo curvo e largura variável. Os dois lados seguem coordenada axial afim em duas metades cúbicas, com desvio transversal controlado e largura positiva interpolada em Bernstein. Mantém os centros de encaixe, raios e tampas cúbicas V1. Tangentes geométricas G1 alinhadas nos encontros internos e tampas; não é C2. Verifica domínio e fecho convexo dos controles no canvas. Não resolve colisões entre segmentos ou união geral de curvas. O desvio é em relação à corda de cada segmento, não uma spline global da criatura.

geometry_organic_refinement compara a mesma identidade de treino do V1 com V2: hydra e serpent (lote 007), broadleaf e willow (lote 008). Curva pescoços, cauda, corpo segmentado, galhos e ramos secundários; conserva os esqueletos, poses, raízes, folhas, juntas e contatos. O mesmo par de parâmetros é aplicado em repouso e pose dos monstros. Se o fecho de controles ultrapassar o canvas, reduz deterministicamente a proposta e registra os valores efetivamente usados; falha explícita se não houver candidato. Não altera V1, contagem do currículo, catálogo de produção, treinamento, validação reservada, VPS ou Terrania. A7_ORGANIC_BRANCH_REFINEMENT_V2, A7_ORGANIC_BRANCH_SAMPLE_V2, A7_ORGANIC_BRANCH_COMPARISON_V1 são candidatos não aprovados, não corpus.

```sh
python -m a7_dataset.geometry_organic_refinement --domain monster --family hydra --seed 7001 --index 0
python -m a7_dataset.geometry_organic_refinement --domain vegetation --family willow --seed 8001 --index 0
python -m unittest discover -s tests -p test_geometry_organic_refinement.py -v
```

Testes escritos para tampas, tangência, parâmetros, replay, contatos e preservação de partes não editadas. Próximas revisões: anatomia específica (cabeças e apêndices), copa e grupos de folhas, visualização comparativa real. Sem homologação visual ou alegação de geração de novos exemplos.
