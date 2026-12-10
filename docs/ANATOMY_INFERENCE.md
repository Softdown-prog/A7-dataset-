# V0.6.7 — inferência canônica de anatomia

Centraliza no Dataset Forge o executor NumPy que o Asset Forge V5.0 implementou temporariamente para o contrato A7_ANATOMY_MLP_V1 V0.6.2. Mesma arquitetura 5→128→128→128, GELU exata, Tanh, 16 x 8 campos, 126 ativos. Sem PyTorch, sem ler corpus, seeds ou alvos, sem fallback. Exige hashes explícitos dos bytes de report.json e weights.npz, valida contrato, famílias, identidade de treino/validação, arquivo NPZ e tensores float32. Não carrega pickle. Arquivos selecionados são lidos uma vez; não altera pesos. Valores inválidos são rejeitados.

```json
{"kind":"anatomy","category":"balanced","canvas":96,"view":"front"}
```

```sh
python -m a7_dataset.anatomy_inference --model-run out/anatomy-pilot --attributes request.json --report-sha HASH_REPORT --weights-sha HASH_WEIGHTS --output out/rig-candidate
```

A7_ANATOMY_INFERENCE_V1: status predicted ou rejected, razão, valores normalizados, rig, domínio da família e proveniência. Por padrão abstém-se de famílias ausentes no treino. --allow-extrapolation permite pesquisa explícita sem acessar alvos de validação/teste. Não equivale à avaliação final. Código 0 predicted, 3 rejected, 2 erro de artefato/contrato. rig.json somente para predicted, result.json sempre quando a inferência é válida. rig_sha256 é hash do JSON canônico sem newline (compatível com ponte V4.5). Nenhum PNG: validade matemática não garante contato raster, proporções plausíveis ou aprovação artística.

O smoke neural compara o executor NumPy com o PyTorch em um checkpoint pequeno realmente treinado, três resoluções e quatro famílias sem abrir teste. Não comprova paridade de pesos da VPS nem qualidade visual. O smoke básico valida hash, abstenção, corrupção e exportação.

## Sincronização Asset Forge

Asset Forge V5.2 revisão d7ae5139e505295f4dd7ad42cb1320fc42363c88 usa backend fixado V0.6.2 para rig, aparência e quatro projeções. Manter esse pin até aprovar paridade e migrar adaptador de inferência para chamar AnatomyModel.predict; preservar recibos antigos, revisar testes de integração e só então aprovar nova revisão. Não copiar executor novamente nem mudar os pins de primitivas/objetos. Roupas, equipamento, poses e direções são autoria explícita no Asset Forge, não pesos treinados. A futura biblioteca de datasets direcionais precisa reutilizar os contratos de autoria e manter vistas do mesmo personagem no mesmo split. Não há homologação VPS ou promoção nesta alteração.
