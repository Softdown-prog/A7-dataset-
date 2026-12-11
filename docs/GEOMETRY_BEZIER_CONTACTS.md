# Lote 013 — contatos de curvas Bézier (V0.9.12)

A7_BEZIER_CONTACT_REQUEST_V1, A7_BEZIER_CONTACT_CORPUS_V1, A7_BEZIER_CONTACT_SAMPLE_V1, A7_BEZIER_GRAPH_CONTACT_V1. Implementação original Python 3.11 stdlib, sem Skia, Bézier.js ou dependências externas. Continuação conceitual de PathOps (referência no lote 011).

Domínio: duas curvas de mesmo grau (quadrático ou cúbico), coordenadas inteiras 0–1000000, eixo X afim crescente compartilhado. Logo, interseção exige t=u. Entrada contém somente operação, grade e pontos de controle. Transformação Bernstein→potência da diferença Y produz polinômio racional de grau <=3. Enumerar t=k/16, fatorar exatamente cada raiz com multiplicidade, e aplicar sequência de Sturm ao residual para rejeitar raízes interiores fora da grade paramétrica. Nenhum epsilon ou arredondamento usado na classificação; coordenadas de contato como pares numerador/denominador. Canvas normalizado em float apenas para representação visual futura. Multiplicidade ímpar interior indica cruzamento; par indica tangência; multiplicidade três é cruzamento estacionário (tangentes coincidentes); extremo classificado separadamente. Coincidência integral é intervalo [0,1], não lista finita. Raízes fora de [0,1] são irrelevantes. Não resolve duas curvas gerais com X não afim, parametrizações diferentes, sobreposição parcial, autointerseção, raízes fora da lattice (rejeição explícita), união ou recorte de curvas. Não confundir resultados exatos neste domínio com algoritmo geral Skia.

Dez famílias: cruzamento quadrático, dois cruzamentos, tangência, disjunção, contato no extremo, três cruzamentos cúbicos, tangência mais cruzamento, cruzamento estacionário, disjunção cúbica e coincidência. Gerador analítico usa fatores originais conhecidos para verificar multiplicidade e quantidade; fatores/família não entram no input. 1000 exemplos planejados, 800 treino (13001–13004) e 200 validação (13901), 20/família/grupo. Protocolo intra-domínio, hashes e replay isolado, deduplicação exata. Testes escritos para contatos conhecidos, degenerações, simetria, rejeição de domínio, contagem de Sturm, replay, adulteração e splits.

Aplicações futuras: encaixe de contornos de tecido, armadura, asas e folhas, localização de pontos de recorte e junção. Próxima fase: recortes curvos com topologia delimitada; não prometer booleanas gerais antes de validar.

```sh
python -m unittest discover -s tests -p test_geometry_bezier_contacts.py -v
python -m workers.pool run --plan workers/plans/curriculum-013.json --output out/curriculum-013
python -m workers.pool status --output out/curriculum-013 --verify
```

Workflow manual; sem CI solicitado, treino, geração ou mudança de VPS. 13000 exemplos planejados no currículo; 6000 previamente confirmados, lotes 007–013 pendentes de recibo.
