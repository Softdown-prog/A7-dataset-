# V0.8.0 — corpus orgânico intra-domínio por grupos de seed

Protocolo separado seed_group_in_domain, contratos A7_ORGANIC_IN_DOMAIN_V1 e A7_ORGANIC_IN_DOMAIN_SAMPLE_V1. NÃO altera os splits OOD existentes, nem substitui o exportador V0.7.9. Usa exclusivamente as famílias marcadas train em cada perfil original, com listas explícitas e disjuntas de seeds globais para treino e validação. Os grupos de seed são compartilhados pelas famílias e nunca atravessam splits. Seeds locais derivados do contrato, perfil, família, seed global e índice; não incluem o split. O gerador rejeita duplicata de receita, RGBA e seed local entre todos os exemplos.

Perfis padrão: wood-v1 (branch_curved, stump_radial), foliage-v1 (rosette_cluster, rounded_shrub), rock-v1 (weathered_oval, moss_cluster). surface-v1 legado exige corpus separado, para evitar mistura silenciosa com especializações. Geração balanceada: cada seed global gera N exemplos por família selecionada; contagens são parâmetros, não quotas de recursos. Não se lê nenhum lote anterior, validação OOD ou teste OOD. Não contém split test. Não interpretar como prova de generalização fora de domínio ou ausência de correlação entre fórmulas.

```sh
python -m a7_dataset.organic_in_domain build --train-seeds 729 730 --validation-seeds 8101 --per-family-per-seed 10 --size 96 --output out/organic-domain
python -m a7_dataset.organic_in_domain verify --corpus out/organic-domain --split train
python -m a7_dataset.organic_in_domain verify --corpus out/organic-domain --split validation
```

Exemplo: 120 treino, 60 validação, 180 no total. Cada versão é uma pasta imutável corpus.json + train/samples.jsonl + validation/samples.jsonl + assets por split. PNGs e receitas originais, hashes, rótulos de materiais por perfil e proveniência. Verificador reconstitui o split solicitado e mapas byte a byte, sem abrir o manifesto oposto; checagem cruzada de duplicatas acontece na construção. A seed não deve ser feature para prever aparência sem objetivo explícito. Treinador deve registrar config_sha256, hash de manifesto, versão do gerador, perfil, famílias e métricas por família.

Não misturar com datasets de outros protocolos, ou rodadas anteriores, sem auditoria independente de IDs, raster e grupos de origem. A distinção de seeds do corpus não prova independência de acervos externos ou anteriores. Treinar só com train; validation para escolher modelo, nunca para atualizar pesos. Teste OOD reservado continua separado. Este é um corpus local experimental, não publicação R2 ou implementação completa do catálogo unificado. Nenhum treinador alterado, nenhum dado real publicado, sem deploy VPS. A integração do consumidor fica a cargo da frente de treinamento.
