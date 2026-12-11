# Currículo geométrico original — Terrania

Meta inicial indicativa: 10.000 exemplos, não requisito de capacidade nem garantia de aprendizagem. Primeiro geometria, depois associação visual, depois acabamento. Fundamentos universais separados do futuro perfil artístico Terrania. Não importar código, assets ou datasets externos; não conceder licença comercial sem decisão do proprietário.

| Etapa | Meta indicativa |
|---|---:|
| Fundamentos: pontos, segmentos, polilinhas, Bézier, círculos, elipses, retângulos e polígonos | 1000 |
| Proporções, simetria, transformações | 1000 |
| Profundidade e volume | 1000 |
| União/interseção e composição | 1000 |
| Anatomia humana e criaturas | 2000 |
| Vegetação | 1000 |
| Rochas e terreno | 1000 |
| Equipamento | 1000 |
| Construções e decoração | 1000 |

## Lote 001: fundamentos

A7_FOUNDATION_CORPUS_V1, A7_FOUNDATION_SAMPLE_V1, A7_CANVAS_GEOMETRY_V1. Dez famílias, 100 exemplos cada (80 train, 20 validation), grupos de seed disjuntos. Código original stdlib Python. Comandos declarativos com nomes Canvas 2D, coordenadas normalizadas x/y em [0,1], y para baixo, ângulos em radianos. Para uso Canvas quadrado, multiplicar coordenadas/radii por dimensão; não multiplicar ângulos. Cada caminho começa em um novo path; arc/ellipse usam volta completa; rect fecha implicitamente. Point é moveTo, não desenha pixel sozinho. Nenhum fill/stroke, RGB, PNG, material, projeção 3D ou código arbitrário. Beziers incluem controles, tangentes, ponto t=.5; áreas/perímetros para formas fechadas, proporções/extent da elipse. Não afirmar que exemplos de uma família constituem 100 fórmulas distintas. Input apenas família e sistema de coordenadas; target programa, propriedades e medidas auxiliares separadas. Proveniência não é feature. Validação de aridade, finitude, margens, não degeneração e convexidade para polígonos gerados; regeneração exata e hash, deduplicação exata dentro do lote. Não é teste OOD, nem similaridade perceptual, nem homologação do treinador. Não misturar automaticamente com A7_GEOMETRY_FIRST_V1: contratos diferentes.

Pedido explícito requests/foundation/terrania-foundations-001.json, workflow Geometry foundations corpus em runner GitHub, somente push desse caminho ou execução manual. Sem treino, deploy, VPS ou promoção. Artefato temporário 30 dias; registrar SHA da revisão; fazer backup somente por decisão do operador. Nenhum output massivo no Git.

```sh
python -m a7_dataset.foundation_geometry build --request requests/foundation/terrania-foundations-001.json --output out/foundations
python -m a7_dataset.foundation_geometry verify --corpus out/foundations --split train
python -m a7_dataset.foundation_geometry verify --corpus out/foundations --split validation
```

Dot: preservar contrato, desenvolver próximas etapas em módulos separados, não substituir dataset histórico. Medir cobertura semântica e estrutural, não apenas volume. Antes de treinar, verificar compatibilidade com consumidor de programas geométricos. Próxima etapa: transformações com pares entrada/saída e invariantes; depois operações de composição e volume. Sem alterar Asset Forge nesta frente.

## Lote 002 — transformações e subdivisão

[Contrato de relações geométricas](GEOMETRY_TRANSFORMS.md), 1000 exemplos solicitados (800/200). O modelo recebe a forma e uma operação; o alvo contém o resultado matemático. Geração pelo pool de workers. Lote 001 confirmado no run 48679292743, artifact 16471027370. Lote 002 sujeito à confirmação do CI; não contar como gerado antes de verificar o recibo.

## Lote 003 — composição de regiões e interseções

[Contrato](GEOMETRY_RELATIONS.md): 1000 relações solicitadas, 800/200; quatro booleanas de retângulos e seis cenários de interseção de segmentos/círculos. Lote 002 confirmado em 48683633438; total confirmado 2000. Sem render ou treinamento.

## Lote 004 — volume e projeções

[Contrato](GEOMETRY_VOLUME.md): 1000 exemplos solicitados (800/200), dez sólidos convexos, câmera ortográfica, faces visíveis e profundidade, sem imagens. Lote 003 confirmado, run 48686377570, total 3000. Lote 004 não contar antes de confirmação.

## Lote 005 — objetos e estruturas compostos

[Contrato](GEOMETRY_ASSEMBLIES.md): 1000 exemplos solicitados (800/200), dez famílias com hierarquia, contatos e extrusão por parte. Lote 004 confirmado no run 48687743629; total confirmado 4000. Sem imagens, não contar lote 005 antes do recibo.

## Lote 006 — anatomia articulada e criaturas

[Contrato](GEOMETRY_ARTICULATION.md): 1000 exemplos solicitados (800/200), dez famílias de esqueletos e poses. Lote 005 confirmado no run 48689631721, artifact 16476186223; total confirmado 5000. Não contar lote 006 antes do recibo. Sem treino.

## Lote 007 — contornos anatômicos

[Contrato](GEOMETRY_CONTOURS.md): 1000 exemplos planejados (800/200) de caminhos Bézier articulados. Lote 006 confirmado no run 48690964653, artifact 16476309453; total confirmado 6000. Execução do lote 007 pendente, workflow manual; não contar antes de recibo. Sem treino.

## Lote 008 — vegetação

[Contrato](GEOMETRY_VEGETATION.md): 1000 exemplos planejados (800/200), dez hábitos vegetais esquemáticos, raízes, caule, ramificações e folhas fechadas. Lotes 007 e 008 ainda sem recibo; total confirmado 6000. Workflow manual, sem treino.

## Lote 009 — rochas e terrenos

[Contrato](GEOMETRY_RELIEF.md): 1000 exemplos planejados (800/200), quatro famílias de rocha e seis superfícies de terreno; alturas, normais e segmentos de nível. Lotes 007/008/009 sem recibo de geração; total confirmado 6000. Workflow manual, sem treino.

## Lote 010 — composições avançadas

[Contrato](GEOMETRY_COMPOSITION.md): 1000 exemplos planejados (800/200) de dez cenas com contatos, grupos, simetria e espaços livres. Dez lotes implementados, 10 mil planejados; total confirmado 6000, 007–010 sem recibo. Próxima meta de 1–3 milhões descrita em [DATASET_SCALE.md](DATASET_SCALE.md). Sem treino.

## Lote 011 — união de contornos

[Contrato](GEOMETRY_UNION_CONTOURS.md): 1000 exemplos planejados (800/200) de dez topologias ortogonais, anéis simplificados e cavidades, sem curvas. Total planejado 11000; confirmado 6000, 007–011 sem recibo. Workflow manual.

## Lote 012 — expansão e contração

[Contrato](GEOMETRY_OFFSETS.md): 1000 exemplos planejados (800/200) de dez cenários de offset ortogonal L-infinito, mudanças de topologia e cavidades. 12000 planejados, 6000 confirmados; 007–012 sem recibo. Workflow manual.

## Lote 013 — interseções Bézier

[Contrato](GEOMETRY_BEZIER_CONTACTS.md): 1000 exemplos planejados (800/200), dez casos de contato, eixo X afim compartilhado e raízes racionais em t=k/16. 13000 planejados, 6000 confirmados; 007–013 sem recibo. Workflow manual.

## Lote 014 — cavidades e recortes curvos

[Contrato](GEOMETRY_CURVED_CUTOUTS.md): 1000 exemplos planejados (800/200), dez arranjos de lentes Bézier disjuntas no eixo X, cavidades e entalhes. 14000 planejados, 6000 confirmados; 007–014 sem recibo. Workflow manual.

## Lote 015 — suavização orgânica

[Contrato](GEOMETRY_SMOOTHING.md): 1000 exemplos planejados (800/200), dez silhuetas esquemáticas, arredondamento seletivo G1 e cantos preservados. 15000 planejados, 6000 confirmados; 007–015 sem recibo. Workflow manual.

## Lote 016 — arcos de fantasia

[Contrato](GEOMETRY_FANTASY_BOWS.md): 1100 exemplos planejados (880/220), onze perfis de ícones originais, mesma topologia básica. Total planejado 16100, 6000 confirmados; 007–016 aguardam recibos. Workflow manual.

## Lote 017 — pictogramas de inventário

[Contrato](GEOMETRY_SHARDS.md): 1000 exemplos planejados (800/200), dez perfis abstratos, 50 blocos. 17100 planejados, 6000 confirmados; 007–017 aguardam recibos. CLI manual.

## Lote 018 — cajados e bordões decorativos

[Contrato](GEOMETRY_CATALOG.md): 1500 exemplos planejados (1200/300), 15 perfis em cinco coroas, 75 blocos. 18600 planejados, 6000 confirmados; 007–018 pendentes. CLI manual.

Revisão dirigida dos lotes 007 e 008: [primitiva de ramificação curva e candidatos V2](GEOMETRY_ORGANIC_REFINEMENT.md). Sem novo lote ou contagem adicional.
