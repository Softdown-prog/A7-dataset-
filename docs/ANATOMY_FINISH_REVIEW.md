# V0.8.5 — revisão frontal de anatomia

V0.8.4, run 48647658064, os dois CIs verdes. Inspecionados seis pares de árvores/casas do artifact 16456253213, PNG/RGBA e folha verificados. IoU de suporte árvores 0.776–0.781; casas 0.874–0.880; todos os componentes visíveis (menor suporte visível 27 pixels na matriz de 96 px). A copa e as raízes são mais elaboradas, a casa sugere lateral e molduras; continuam aproximações 2D. Não homologar automaticamente.

Artifact 16456178215: os três humanoides train balanced/slender/sturdy, 96 px, seed 729, foram inspecionados e tiveram hashes PNG/RGBA verificados. Rosto sem feições, mãos e pés simples, membros com aparência de cápsulas, tecido repetitivo. Três hashes adicionais congelados.

A7_ANATOMY_FINISH_RECIPE_V1, review-only, contém família train, seed e size. Mantém topologia original de 16 partes, pivôs, centros, rotações e profundidade declarada. Amplia moderadamente raios de ombros, mãos, botas, pernas e cabeça; recalcula máscaras e contatos pelo validador estrito de anatomia. Não altera comprimentos dos ossos nem os contratos de FK. Aparência frontal usa olhos, sobrancelhas, nariz e boca como detalhes de albedo, região de polegar/palma, sola de calçado, gola e dobras aproximadas, textura menos periódica, sombra de contato local. Não introduz dedos articulados, expressão facial, sombras físicas ou novas poses. Pode perder detalhe abaixo de um pixel, e as cápsulas continuam uma aproximação. Nenhum treinador deve consumir o wrapper como se fosse uma receita de produção.

```sh
python -m a7_dataset.anatomy_finish_review --seeds 729 730 731 --size 96 --output out/anatomy-finish
```

A7_ANATOMY_FINISH_REVIEW_V1: nove pares originais, três famílias e três seeds fixos, mapas de candidato recalculados (mask, depth, normal, parts, albedo), geometria base/candidata, IDs de grupo, 15 contatos verificados por receita, visibilidade e hashes. Testes adicionados para topologia/FK e mapas em 64/96/256 px, reprodutibilidade e rejeição de famílias reservadas. Não executados localmente nesta sessão; CI gera os candidatos para inspeção. Validação/teste OOD não acessados para refinamento. Sem promoção, alteração de treinador ou VPS. Próximo: inspecionar pares, ajustar silhuetas e transições anatômicas quando necessário, revisar rochas e orgânicos antes da expansão.
