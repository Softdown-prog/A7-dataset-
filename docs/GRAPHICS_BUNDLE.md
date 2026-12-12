# Pacote de revisão estático A7_GRAPHICS_REVIEW_BUNDLE_V1

Exportação opt-in do Graphics Core, não corpus nem asset aprovado. Aceita A7_GRAPHICS_SURFACES_V1/V2/V3 e A7_GRAPHICS_LIGHTING_V1. PNGs originais, sem redimensionar ou reconverter; height preserva 16 bits, IDs discretos, RGBA e cobertura preservados. Não inventa camera_depth. Máscaras semânticas são representadas por IDs e grupos no manifesto, não arquivos binários separados nesta versão.

## API e painel

POST /api/v1/graphics-bundle, autenticado: {recipe, expected:{recipe_sha256, channels:{nome:sha256}}}. expected usa hashes da prévia de superfícies ou de graphics-lighting-inspect. Exige todos os oito canais, mais lit quando iluminado. Valida hash da receita antes de renderizar, gera uma vez, verifica recibos e compara hashes de todos os PNGs com a prévia. Qualquer divergência rejeita o ZIP (renderize novamente). Não aceita upload de PNGs, paths ou manifestos do cliente. Retorno {manifest, archive:{name, media_type, bytes, sha256, base64}}. Descoberta capabilities.graphics_bundle.

Botão Baixar pacote ZIP completo na prévia do Studio. Usa receita validada da última resposta, desabilita durante operação, descarta resultado de revisão/conexão alterada. Verifica recibo, hashes de canais e byte count; verifica SHA256 do arquivo no browser quando Web Crypto está disponível, sem exigir HTTPS em ambiente local. Servidor sempre verifica hashes dos canais. Não é assinatura digital nem prova de autenticidade externa.

## Conteúdo

- recipe.json: receita completa canônica editável.
- manifest.json: manifesto original dos passes, com legenda, formatos, escalas e hashes; paths relativos à raiz do ZIP.
- beauty.png, albedo.png, normal.png, height.png, emissive.png, coverage.png, part_ids.png, material_ids.png.
- Quando iluminado: lit.png, lighting.json (recibo original da iluminação), surface.json (receita de superfície independente). Propriedades de materiais ficam na receita completa, não em mapas PBR inventados.
- bundle.json: índice de todos os demais arquivos, bytes e SHA256, disponibilidade de canais, dimensões e flags de revisão. Não inclui hash de si próprio; hash do ZIP inteiro é informado na resposta.

Ordem lexicográfica, timestamps fixos 1980, atributos fixos, ZIP_STORED (PNGs já comprimidos), sem arquivos externos, sem writes no disco do servidor. Teto defensivo de 32 MiB para payload e ZIP, além dos limites existentes da cena; rejeita excesso sem reduzir resolução ou qualidade. Uma nova renderização para confirmar paridade, consumo de memória inclui ZIP e base64; sem benchmark. Reprodutibilidade de bytes esperada no mesmo ambiente. Exportação de atlas animado e outros backends ainda pendente. Testes escritos para paridade, hashes, rejeição, determinismo e autenticação; não executados. Sem CI, treinamento, deploy ou aprovação automática.
