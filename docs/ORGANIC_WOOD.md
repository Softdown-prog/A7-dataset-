# V0.7.6 — madeira orgânica

Perfil separado wood-v1: A7_ORGANIC_WOOD_RECIPE_V1, A7_ORGANIC_WOOD_BATCH_V1, A7_ORGANIC_WOOD_SAMPLE_V1. Preserva receitas e sementes surface-v1. Campos explícitos schema,family,size,seed,angle,width,length,depth,bend,detail,branches,bark,cut,light,ambient. RGB e luz editáveis, sem estilo de jogo. CPU NumPy, sem meshes e sem imagem externa. Curvas quadráticas amostradas para avaliar distância a centroline afilada; altura analítica e união por maior relevo. Aproximação 2D, não geometria 3D nem reconstrução de imagem. Casca usa sulcos longitudinais e detalhe multiescala; face cortada usa anéis com fissuras. Raízes radiais, ramos curvos, tronco cortado, raízes bifurcadas. O relevo local é aproximado; não simula sombra de contato ou material físico.

Train branch_curved/stump_radial; validation log_cut; test root_fork. Separação por fórmula e não garantia de independência estrutural entre primitivos compartilhados. Não ajustar com teste. Materiais 0 fundo,1 casca,2 face cortada; mapa de profundidade relativo ao depth declarado, normal e albedo independentes. Recoloração não muda geometria ou material labels. Mesmos formatos PNG do perfil anterior. Não há aprovação automática.

```sh
python -m a7_dataset.organic_batch --profile wood-v1 --count 24 --seed 729 --size 96 --review --output out/wood
```

A folha de revisão contém só treino; CI publica também PNGs RGBA individuais de treino, receitas e mapas, permitindo comparação com referências sem reconstruir alfa de folha opaca. Nenhuma geração de produção, promoção ou treino iniciado. Integração com painel/gerenciador/pedido público e Asset Forge ainda pendente; não apresentar como contrato já suportado. Próximo: hierarquia de folhagem, refinamento de pedra/musgo com perfil versionado, homologação visual e exportador supervisionado.
