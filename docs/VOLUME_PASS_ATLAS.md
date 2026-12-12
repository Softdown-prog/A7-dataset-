# Atlas sincronizado de animação — A7_VOLUME_PASS_ATLAS_V1

Consome uma sequência A7_VOLUME_ANIMATION_PASSES_V1 já exportada. Não refaz rig, poses, iluminação ou rasterização. Mantém o diretório original e o contrato anterior intactos. CLI em duas etapas:

```sh
python -m a7_dataset.volume_engine.volume_animation_passes --recipe recipe.json --clip walk.json --size 96 --output out/walk-frames
python -m a7_dataset.volume_engine.volume_pass_atlas --source out/walk-frames --output out/walk-atlas
```

Opção --max-edge (padrão 4096, máximo 4096) precisa comportar quatro linhas inteiras. Mesma paginação de todos os canais, colunas de quadros consecutivos e linhas south/east/north/west. Exemplo: 32 quadros a 96 px, uma página 3072×384; 32 a 1024 px, oito páginas de 4096×4096. Não reduz resolução, não recorta alpha, não recentra, não interpola nem mistura pixels. Sem padding/extrusão nesta versão; consumidores devem usar sampling apropriado e controlar bleeding nas bordas. O pivô permanece o informado pela origem (null se não declarado).

Cada page-NN contém beauty, albedo, normal, emissive (RGBA8), coverage (L8), camera_depth, part_ids e material_ids (L16). PNGs de 16 bits preservam valores inteiros, não conversão para RGBA ou L8. Height analítico indisponível. atlas.json contém dimensões, retângulo de cada frame, página, ordem, duração, loop, faixa de profundidade compartilhada, legendas e grupos de IDs, hash de cada PNG de origem e atlas e recibos. recipe.json, clip.json, request.json e mask_spec.json (opcional) copiados byte a byte; source-animation.json é recibo da sequência, seus caminhos de frames referem-se ao diretório original, não a arquivos presentes no atlas.

Valida hashes e tamanhos de PNGs, cabeçalhos IHDR, formatos, receitas, manifestos de frames, identidade do clip, dimensões e metadados compartilhados. SHA256 confere integridade, não assinatura. Só monta um canal de uma página por vez: maior matriz RGBA a 4096² ocupa 64 MiB, além de buffers de codificação/PNG, tile e metadados; não é medição de pico. Publica diretório novo após sucesso, limpa staging em falhas e recusa saída existente. Sem dependências novas, execução CPU. Ainda não há ZIP animado, interface de download, homologação no jogo ou benchmark. Testes de paridade pixel a pixel, paginação, PNG16, determinismo e corrupção escritos; não executados nesta etapa. Sem CI, treino, deploy ou aprovação automática.

## Pacote de revisão

[ZIP animado V1](VOLUME_ANIMATION_BUNDLE.md) empacota os atlas existentes e seus recibos sem rerender, em fluxo, com verificação e publicação sem substituir arquivos.
