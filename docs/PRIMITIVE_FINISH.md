# V0.8.2 — acabamento de primitivas, candidato isolado

Matriz real V0.8.1, run 48641039202, artifact 16453052873: 49 PNGs individuais e seis folhas de revisão, hashes PNG/RGBA conferidos. Primitivas mantêm volume legível, mas algumas bordas são serrilhadas e superfícies lisas; madeira com faixas repetidas, metal com bandas regulares, tecido com padrão quadriculado. Prioridade inicial: acabamento de materiais, sem alterar suporte geométrico ou mapas antigos.

A7_PRIMITIVE_FINISH_RECIPE_V1 envolve receita base e texture_seed explícita. Render candidato só para famílias oficiais train (ellipsoid, capsule, bevel, diamond, hexagon, cross); rejeita famílias reservadas. Cinco materiais usam campos de baixa/média/alta frequência, grão local, fibras deformadas, poros, veio de pedra e trama atenuada pela resolução, com rugosidade aproximada e brilho limitado. Não é simulação física, não introduz relevo no mapa geométrico e não promete maior realismo. As bordas continuam binárias; antialias e mudança de geometria exigirão contrato próprio. Geometria, alpha, depth/normal/mask permanecem os da receita base. Albedo candidato separado. A revisão congela mais 11 hashes de raster legado (seis formas e cinco materiais), todos obtidos no CI anterior; não são prova para todos os seeds.

```sh
python -m a7_dataset.primitive_finish --seed 729 --size 96 --output out/primitive-finish
```

A7_PRIMITIVE_FINISH_REVIEW_V1: 11 pares, PNGs individuais, mapas legados e albedo novo, IDs de grupo por receita base para não contar os dois acabamentos como exemplos independentes, métricas descritivas, hashes e folha lado a lado. Sem treinamento, promoção, integração ao catálogo ou aprovação artística. Testes cobrem suporte, determinismo, hashes antigos e rejeição de famílias reservadas. CI publica revisão sintética; homologação visual dos candidatos após execução continua obrigatória. Revisar objetos, anatomia, V2 orgânicos e rochas separadamente antes de expandir. Não modificar Asset Forge ou VPS.
