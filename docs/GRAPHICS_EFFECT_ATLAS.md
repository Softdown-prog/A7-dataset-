# A7_GRAPHICS_EFFECT_ATLAS_V1

Empacota uma sequência A7_GRAPHICS_EFFECT_ANIMATION_SEQUENCE_V1 existente. Não rasteriza nem recalcula iluminação, não interpola nem redimensiona pixels. Revalida a receita temporal e os pedidos V3 de cada quadro usando os operadores de geometria atuais; não é migração automática de versões antigas. Confere dimensões, timing, flags, identidade dos pedidos, manifesto da base, recibos e hashes dos arquivos. Valida os oito passes nativos da base, preserva PNG16 de altura e mantém a emissão dos efeitos separada. Não fabrica mapas de profundidade.

```sh
python -m a7_dataset.graphics_core.effect_animation --family fire --output out/fire-sequence
python -m a7_dataset.graphics_core.effect_atlas --source out/fire-sequence --output out/fire-atlas
```

Paginação quadrada aproximada, ordem de leitura horizontal e depois vertical. --max-edge padrão 4096, configurável de um quadro até 4096. Sem padding/extrusão: usar sampling adequado e evitar bleeding em runtime. Exemplo 12 frames de 96 px: uma página de 384×288, oito atlas. Para 32 frames de 512 px e --max-edge 2048: duas páginas de 2048². Células não usadas são zero. Cada página contém base_relit, effects, effect_emissive, composite, effect_coverage, composite_coverage, visible_effect_coverage, visible_effect_emissive. base e occluder_coverage ficam em shared/ uma única vez; não são repetidos no atlas. Todos os canais variáveis têm a mesma geometria de página. RGB residual sob alpha zero é preservado.

atlas.json registra layout, retângulos por quadro, tempos, hashes dos PNGs de origem, arquivos resultantes, caminhos dos recibos e escopo estático. clip.json, source-sequence.json (recibo da sequência de origem), base_maps/, shared/ e requests/manifestos de cada frame são preservados byte a byte, sem duplicar os PNGs individuais variáveis. Os caminhos de PNG individuais no recibo original referem-se à sequência de origem; não estão no novo diretório. Verifica pixel a pixel a decodificação da página produzida, com uma página/canal e um tile por vez; matriz RGBA máxima 64 MiB a 4096² (além de buffers e metadados, não benchmark). Staging limpo em falhas; saída existente recusada, requer destino estável durante publicação. Sem novas dependências.

CLI local, sem ZIP, GIF, interface visual, integração com jogo ou homologação. Testes de layout, paridade pixel a pixel, determinismo e corrupção escritos; execução integral pendente. Sem CI, treinamento, deploy ou aprovação automática.
