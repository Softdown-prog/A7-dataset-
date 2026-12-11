# Refinamento orgânico V2 — lotes 007 e 008

Primeira rodada dirigida a monstros e vegetação. O módulo geometry_organic_branches acrescenta uma primitiva reutilizável: tubo de eixo curvo e largura variável. Os dois lados seguem coordenada axial afim em duas metades cúbicas, com desvio transversal controlado e largura positiva interpolada em Bernstein. Mantém os centros de encaixe, raios e tampas cúbicas V1. Tangentes geométricas G1 alinhadas nos encontros internos e tampas; não é C2. Verifica domínio e fecho convexo dos controles no canvas. Não resolve colisões entre segmentos ou união geral de curvas. O desvio é em relação à corda de cada segmento, não uma spline global da criatura.

geometry_organic_refinement compara a mesma identidade de treino do V1 com V2: hydra e serpent (lote 007), broadleaf e willow (lote 008). Curva pescoços, cauda, corpo segmentado, galhos e ramos secundários; conserva os esqueletos, poses, raízes, folhas, juntas e contatos. O mesmo par de parâmetros é aplicado em repouso e pose dos monstros. Se o fecho de controles ultrapassar o canvas, reduz deterministicamente a proposta e registra os valores efetivamente usados; falha explícita se não houver candidato. Não altera V1, contagem do currículo, catálogo de produção, treinamento, validação reservada, VPS ou Terrania. A7_ORGANIC_BRANCH_REFINEMENT_V2, A7_ORGANIC_BRANCH_SAMPLE_V2, A7_ORGANIC_BRANCH_COMPARISON_V1 são candidatos não aprovados, não corpus.

```sh
python -m a7_dataset.geometry_organic_refinement --domain monster --family hydra --seed 7001 --index 0
python -m a7_dataset.geometry_organic_refinement --domain vegetation --family willow --seed 8001 --index 0
python -m unittest discover -s tests -p test_geometry_organic_refinement.py -v
```

Testes escritos para tampas, tangência, parâmetros, replay, contatos e preservação de partes não editadas. Próximas revisões: anatomia específica (cabeças e apêndices), copa e grupos de folhas, visualização comparativa real. Sem homologação visual ou alegação de geração de novos exemplos.

## Segunda rodada — detalhes anatômicos e folhagem V3

A7_ORGANIC_DETAIL_REFINEMENT_V3 / A7_ORGANIC_DETAIL_SAMPLE_V3 / A7_ORGANIC_DETAIL_COMPARISON_V1. Candidato opcional que compõe V2 sem modificar os módulos anteriores. Hidra: três cabeças, cada uma com focinho e olho; serpente: uma cabeça, focinho e olho. Elipses cúbicas orientadas pelo último osso em repouso e pose, com centro da cabeça no encaixe da junta. Focinho sobreposto à cabeça; olho contido no losango inscrito na elipse (limite conservador dos controles). Para árvores broadleaf, duas folhas adicionais por âncora existente, em leque; willow, três folhas pendentes por âncora. Folhas originais e conexões V1/V2 preservadas. Detalhes com IDs, pais e âncoras explícitos, sem alegação de oclusão correta, ausência de colisões entre grupos, união de silhueta, anatomia final ou avaliação visual. Escala dos detalhes reduzida em caso de clipping, valores finais registrados. Mesmas sementes de treino e índices autorizados de V2; não acessar split reservado. Nenhuma mudança de corpus, treinador ou catálogo de produção.

```sh
python -m a7_dataset.geometry_organic_details --domain monster --family hydra --seed 7001 --index 0
python -m a7_dataset.geometry_organic_details --domain vegetation --family broadleaf --seed 8001 --index 0
python -m unittest discover -s tests -p test_geometry_organic_details.py -v
```

Pré-verificação aritmética independente em JavaScript do limite de contenção do olho (2880 combinações de orientação e parâmetros extremos); não substitui integração Python. Testes escritos de identidade, replay, fechamento, hierarquia, detalhes, preservação de V2 e rejeições. Próxima rodada: prévias reais e composição de copas/cabeças mais características; sem promover automaticamente.
