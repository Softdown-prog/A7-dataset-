# V0.9.17 — catálogo e geração sob demanda + lote 018

Registro fechado ampliado de 3 para 18 geradores, cobrindo os módulos dos lotes 001–018. Preserva formatos antigos. A7_RECIPE_CATALOG_V1 enumera módulos e famílias disponíveis, não homologação. CLI catalog não gera dados; sample gera uma única linha determinística mediante plano explícito, família, split, seed e índice permitidos. Inclui identidade da revisão do pacote e Python. Não grava corpus, não certifica deduplicação ou aprovação. O lote 001 tem contrato histórico distinto: sample_id é hash do programa-alvo e condições repetidas por família são intencionais; deduplica programa em vez de input. Demais lotes preservam hash entrada/alvo e deduplicação de input. Compatibilidade de código, não execução de todos os geradores. Como a identidade prende pacote inteiro, planos gravados pela revisão anterior precisam da revisão antiga para retomar; não sobrescrever.

Lote 018: A7_FANTASY_STAFF_REQUEST_V1 / A7_FANTASY_STAFF_CORPUS_V1 / A7_FANTASY_STAFF_SAMPLE_V1 / A7_FANTASY_STAFF_ICON_V1. Quinze rótulos candidatos associados a quatro bordões e onze cajados do Terrania. Cinco modelos originais de coroa, três camadas (haste retangular, coroa e ornamento), contato por segmento compartilhado, detalhe contido na haste, coordenadas abstratas e contornos validados pelo gerador de pictogramas. Variações de proporção/posição, sem simulação física, textura, raster, ramo curvo, animação ou arte homologada. 1500 exemplos planejados (1200 treino, 300 validação), sementes 18001–18004/18901, 75 blocos de 20. Não são quinze topologias distintas. Testes escritos para catálogo, contrato histórico, replay, contatos, adulteração de geometria e auditoria de blocos.

```sh
python -m a7_dataset.geometry_shards catalog
python -m a7_dataset.geometry_shards sample --request workers/plans/shards-018.json --split train --family ivy --seed 18001 --index 0
python -m a7_dataset.geometry_shards plan --request workers/plans/shards-018.json
python -m unittest discover -s tests -p test_geometry_catalog.py -v
```

Sem CI, treinamento ou execução massiva. Total planejado 18600, confirmado anteriormente 6000. Ainda falta validação Python dos lotes pendentes, medição de custo, paralelismo e índice persistente entre releases. Próximo: roupas e composição reutilizável; prioridade validar antes de escalar.

## Revisão opcional do lote 018 — candidato V2

`python -m a7_dataset.geometry_staff_refinement --family ivy --seed 18001 --index 0` retorna comparação JSON do mesmo exemplo V1 com candidato V2, restrita aos grupos de treino 18001–18004 e índices 0–19. V1 permanece intacto; não entra no catálogo de corpus nem altera contagem. Seis camadas: haste, coroa com arredondamento seletivo, ornamento, gema interna e duas faixas. Os extremos da base da coroa permanecem agudos para preservar contato. Contenção por winding e interseção exatas, gema afastada de triângulos dos cantos, detalhes da haste não sobrepostos. Sem raster, cor/material, ramificações curvas na haste ou aprovação. Pré-checagem JS das cinco coroas; suíte Python escrita, pendente. Comparação visual e nova revisão antes de promover qualquer candidato.
