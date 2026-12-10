# V0.8.3 — acabamento de objetos existentes

Revisão real de 12 objetos train (seed 729, 96 px), artifact 16456575940, run 48644745005. PNG/RGBA e folha conferidos. Espadas legíveis mas simples, escudos com face de madeira uniforme, árvores com copas geométricas e textura semelhante a tecido, casas com telhado e paredes pouco articulados. Em paralelo, os 11 pares do acabamento de primitivas (artifact 16455586108) tiveram hashes conferidos: metal e couro visualmente menos listrados, madeira/pedra ainda merecem avaliação. Não é aprovação de arte.

A7_OBJECT_FINISH_RECIPE_V1: receita de objeto base (versões 1/2) e texture_seed. Apenas famílias train sword/shield/tree/house dos três perfis existentes. Mantém geometria, partes visíveis, contatos e alpha; usa normais originais e acabamento por papel sem mudar compositor legado. Fibras e juntas em madeira, couro da empunhadura, brilho metálico limitado, nervura luminosa da lâmina, manchas multiescala nas copas (não folhas individuais), telhas, juntas de alvenaria e caixilhos aproximados por albedo. Detalhes atenuados em partes pequenas. Sombra de contato local aproxima escurecimento por ordem de camadas; não é sombra física. Silhuetas antigas ainda são simples, este refinamento não as resolve. Nenhuma peça adicional, sem mudança de proporções ou antialias.

```sh
python -m a7_dataset.object_finish --seed 729 --size 96 --output out/object-finish
```

A7_OBJECT_FINISH_REVIEW_V1: 12 pares, 12 hashes legados congelados, albedo novo, PNGs de cada versão e mapas base de mask, depth, normal, parts. ID de grupo por receita base (não contar versões como exemplos independentes). Flags de aprovação falsas. Revisão de candidatos pendente; não usar como dados promovidos. Famílias chest/tower reservadas e não renderizadas neste laboratório de refinamento. Não alterar treinador, painel, VPS ou Asset Forge. Próximo: comparar pares reais, revisar silhuetas/encaixes das construções e copas com contrato estrutural separado, anatomia e revisão orgânica restante.
