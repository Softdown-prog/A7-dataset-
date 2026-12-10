# V0.6.1 — esqueleto 2D matemático

A7_ANATOMY_RIG_V1 usa 16 frames locais, cada um com papel, pai, deslocamento do pivô no referencial do pai, deslocamento do centro no referencial próprio, rotação relativa (radianos), raios e relevo. Raiz usa coordenadas absolutas. O eixo Y aponta para baixo. As âncoras são os pontos normalizados originais, não os pixels aproximados de contato. Cinemática direta reconstrói posições e ângulos da pose original e propaga rotações locais explícitas preservando distâncias entre pivôs e dimensões das partes. Não implementa IK, limites de articulação, colisão, render de novas poses ou quatro direções. Não garante que uma pose arbitrária preserve contatos raster. A aparência completa permanece na receita de origem; o rig não é codec de toda a receita.

```sh
python -m a7_dataset.anatomy_rig_export --batch out/anatomy --output out/rigs --verify-assets
```

Verifica identidade da sequência original, hashes, proveniência e contagem do split solicitado. Opcionalmente verifica hashes dos PNGs; não declara paridade raster ou aprovação artística. Treino por padrão; validação explícita; teste exige --final-test. Nunca abre os demais arquivos de split. Exporta rigs.jsonl e rigs-meta.json em pasta nova, com contrato e hashes. Sem treino ou promoção.

Sincronização: Asset Forge V4.3 aceita comandos de objetos e inferência de grafos do Dataset Forge V0.6.0 em revisão fixada; primitivas continuam V0.5.7. Não atualizar pins só porque houve release. Anatomia e rig são contratos independentes; requerem adaptador e homologação futura. Preserve checkpoints anteriores e execute testes de integração com pesos reais explicitamente selecionados.

V0.6.2: [piloto de regressão de frames locais](ANATOMY_PILOT.md) com avaliação por famílias de proporção e baselines independentes.
