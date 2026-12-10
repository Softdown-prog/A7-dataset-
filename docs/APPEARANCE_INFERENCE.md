# V0.7.0 — executor portátil de aparência

A7_APPEARANCE_INFERENCE_V1 carrega A7_APPEARANCE_MLP_V1 com NumPy, sem PyTorch. Valida contrato, 22.695 parâmetros, separação de famílias, hashes explícitos, membros NPZ e arrays float32 finitos. Recebe atributos (kind anatomy, category, canvas, view front, style) e rig explícito da mesma condição. Sem corpus/target/seed, sem alterar rig. A saída predicted é apenas um outfit em A7_CHARACTER_OUTFIT_V1; não comprova validade raster. Rejeita famílias não treinadas por padrão, extrapolação somente com flag explícita e sem acessar alvos. Código 0 predicted, 3 rejected, 2 erro de contrato. Saída atômica sem sobrescrever.

```sh
python -m a7_dataset.manager --root out/library generate --id clothes-001 --kind appearance --count 150
python -m a7_dataset.manager --root out/library train --dataset clothes-001 --run clothes-model-001 --epochs 25
python -m a7_dataset.appearance_inference --model-run out/library/runs/clothes-model-001/model --attributes request.json --rig rig.json --report-sha HASH_REPORT --weights-sha HASH_WEIGHTS --output out/outfit
```

Painel: geração separada do editor. Selecionar anatomia, criar prévia, escolher estilo e treino de aparência. O servidor usa a receita anatômica fornecida como contexto, valida hashes do catálogo e tenta renderizar o outfit previsto. Se rejeitado, não apresenta imagem como válida. Nenhuma gravação no corpus. O teste neural compara saídas numéricas/logits NumPy e PyTorch em checkpoint sintético treinado; não atesta qualidade real. Asset Forge deve consumir outfit e rig no contrato existente, após homologação; os pins atuais não foram alterados. Nenhuma execução VPS ou promoção automática.
