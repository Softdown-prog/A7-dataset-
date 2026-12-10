# Inferência experimental V0.5.6

A ponte local usa apenas NumPy/Pillow, sem PyTorch, rede, APIs, serviço HTTP ou alteração no Asset Forge. O consumidor escolhe explicitamente a pasta de um treino concluído com report.json e weights.npz. O contrato compartilhado define ordem das features, arquitetura MLP, campos de saída e GELU exata. Valida hash SHA-256, schema, arquitetura, ordem, nomes, shapes, dtype float32 e valores finitos. NPZ sem pickle. Hash detecta corrupção, não autentica autoria; aceitar somente modelos locais confiáveis. A leitura restringe o tamanho ao contrato fixo do modelo, não recursos de treino.

Exemplo request.json:
```json
{"kind":"primitive","category":"ellipsoid","canvas":96,"aspect":"balanced","relief":"medium","color":[150,100,70]}
```

```sh
python -m a7_dataset.inference --model-run out/neural-pilot --attributes request.json --output out/candidate
```

Saída A7_PRIMITIVE_INFERENCE_V1 em result.json, com identidade do modelo, pedido, previsão numérica (quando disponível), status candidate ou rejected e motivo de rejeição. Candidato válido tem recipe.json, commands.json (A7_DRAW_COMMANDS_V1), prediction.png e hash. Rejeição não gera desenho substituto. Código de saída 0 para candidato, 3 para rejeição, 2 para erro de entrada/modelo. Não sobrescreve execução anterior. Nenhum target, seed, corpus ou lookup de receitas é usado na inferência.

Novos treinos registram as combinações categoria/material observadas no treino. Pedidos fora desse suporte são rejeitados; suporte não garante qualidade ou cobertura de todas as proporções. Relatórios antigos V0.5.5 continuam legíveis: categorias vêm da validação (o treinador exigia igualdade com treino); sem comprovação de materiais, só pedidos sem material explícito são aceitos, com aviso legacy_material_support_unverified. A inferência NumPy e PyTorch são comparadas com tolerância numérica; não se promete igualdade bit a bit, e casos na fronteira do decoder podem divergir. O decoder e os critérios atuais não mudam.

Nenhuma promoção artística ou automática. A receita é o contrato experimental Dataset Forge, não o contrato Canvas do Asset Forge. Futuramente o consumidor deverá validar a tradução, comparar renderizações e decidir explicitamente se aceita candidatos. O piloto continua restrito a primitivas; não inventa fórmulas nem aprende texto livre. O trabalho nesta interface não depende de resultados positivos do primeiro treino.
