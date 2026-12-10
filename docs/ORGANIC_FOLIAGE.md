# V0.7.7 — folhagem hierárquica original

Perfil foliage-v1, contratos A7_ORGANIC_FOLIAGE_RECIPE_V1/BATCH_V1/SAMPLE_V1 (prefixo A7_ORGANIC_FOLIAGE_). Fórmulas 2D CPU independentes de jogo, sem imagens externas. Receitas explícitas: seed, tamanho, família, ângulo, extensão, largura/comprimento de folhas, profundidade, ramificações, folhas por ramo, detalhe, três cores, luz e ambiente. A hierarquia determinística tem raiz, ramos e folhas ancoradas nos ramos, com IDs estáveis; não é um rig de animação. Máscaras curvas, nervuras, sobreposição por altura analítica e variação de tom. Profundidade local aproximada, não sombra física ou oclusão 3D. Pode haver folhas totalmente encobertas ou detalhes subpixel em baixa resolução; sem garantia de aprovação visual.

Train: rosette_cluster, rounded_shrub. Validation: fern_fronds. Test: branching_sapling. Isolamento por família de fórmula, com primitivas compartilhadas; não medir generalização com o teste durante desenvolvimento. Labels: 0 fundo, 1 ramo, 2 folha, 3 nervura. Parts: IDs visíveis (0 fundo), distintos de materiais. PNG RGBA individual, máscara, profundidade 16 bits, normal, materiais, albedo e partes. Recolorir não altera geometria. A auditoria existente agora reconhece os três perfis, re-renderiza e confere hashes e splits, detecta duplicatas entre lotes. Auditoria de integridade offline lê todos os splits, não é entrada de treino nem avaliação neural.

```sh
python -m a7_dataset.organic_batch --profile foliage-v1 --count 24 --seed 729 --size 96 --review --output out/foliage
python -m a7_dataset.organic_audit out/foliage
```

CI gera lote sintético, audita madeira e folhagem e publica somente imagens/receitas/mapas de treino e relatório. Sem treinamento, promoção ou alteração VPS. Sem integração ainda ao painel, gerenciador de treino ou Asset Forge. Próximo: refinamento de pedra/musgo e transições materiais; revisar prévias antes de treinar e criar exportador/treinador compatível. Estilos de jogos permanecem fora do corpus.
