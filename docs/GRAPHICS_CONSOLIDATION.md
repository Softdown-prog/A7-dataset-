# Consolidação gráfica — etapa 2

Revisão da base 20858aa4ac007a3ce7d12155db835c8c110e1ed0. Sem CI, treino, deploy ou promoção.

## Alterações

- Texturas: quando detail_weight é exatamente zero, retornar campo de zeros com a forma broadcast esperada, evitando quatro avaliações de ruído. Mantém a mistura de pigmento médio em espaço linear e o alpha, não remove o material nem reduz a resolução.
- Iluminação: conferir assinatura/IHDR e bit depth/color type dos PNGs nativos (RGBA8, L8, L16), faixa de altura finita crescente e códigos de material únicos 1..255 antes da LUT. Não converter automaticamente canais incompatíveis. Mantém o cálculo de iluminação válido.
- Regressões unittest adicionadas para paridade de textura, ausência de amostragem desnecessária e recusa de mapas/legendas incompatíveis.

## Evidência local isolada (não homologação)

Ambiente Python 3.13.5, NumPy 2.3.5, Pillow 12.3.0; não é a combinação pinada do projeto. Sem clone completo (DNS indisponível) e sem Skia/Flask. Foram reconstruídos localmente os arquivos recuperados pelo conector e conferidos os Git blob SHA-1 antes e depois da alteração:

| Módulo | Original | Candidato |
|---|---|---|
| surface_texture.py | f6ec708a0870ed30881b963ac7e9721a2d5aa483 | 264ecd88bedc09bd572c054a7b961f3a9796535f |
| surface_lighting.py | a824edb046fea2cc3db2c0c06d4913ac0f38fd37 | 6243541efb789f13eb005717d56d7d315e75500d |

Imports externos ao escopo isolado foram substituídos por adaptadores mínimos (contrato para textura, encode PNG Pillow e módulos de dependência para iluminação); não foi executada a importação integral do pacote. Não confundir estes checks com a suíte unittest do repositório.

- 7 famílias, grade 101×101 por família: padrões finitos em [-1,1], repetição exata e mudança com seed diferente.
- 105 comparações RGBA antes/depois: 7 famílias × 5 tamanhos (32,70,96,256,512) × 3 frequências (preset, 64, 1), seed 123, rotação 37°, alpha misto. Igualdade exata dos arrays e alpha, preservação de pixels transparentes. Caso adicional com mock que impede chamada de pattern quando peso=0.
- Microteste: weave 96×96 opaco, frequência [64,64], 12 repetições por versão; mediana observada 4.0239 ms → 0.8315 ms. Aproximadamente 4.84× neste caso, não extrapolar a outros materiais, resoluções, cenas ou VPS.
- Iluminação com mapas PNG sintéticos de 32 px: ausência de luz, emissão isolada, luz frontal/traseira, alcance pontual, especular e rugosidade, invariância de chunking e alpha parcial. Arrays válidos iguais antes/depois. Três formatos incompatíveis e três manifestos inválidos recusados pelo candidato.
- Suite integral, render real Skia, interface Flask, Docker, ZIP e benchmarks de CPU/RAM em produção continuam pendentes. Nenhuma aprovação artística.

Próxima revisão: integrar validação de todos os canais, recibos e caminhos de execução no painel; homologar com dependências pinadas em ambiente autorizado.

## Consolidação 3 — integridade semântica

Novo verificador de mapas vetoriais opacos no retorno de prévia, inspeção iluminada e exportação ZIP estática. Confere cabeçalho e formato PNG nativo, dimensão, bytes, SHA256, bounding box, alpha compartilhado (incluindo lit), normais unitárias quantizadas (tolerância 0,015), altura zero fora da cobertura, correspondência entre IDs de partes e materiais e grupos semânticos. Não modifica bytes nem confunde altura com profundidade de câmera. Testes de regressão usam PNGs sintéticos reais e mutações com hashes recalculados. Não prova alinhamento geométrico de pigmentos nem aprovação artística. Suite completa e Skia/Flask pendentes.

## Consolidação 4 — fronteira dos efeitos

Drawing Lab usa coordenadas em pixels, gradientes translúcidos e máscaras referenciadas; Graphics Surfaces usa caminhos normalizados e mapas de superfície opaca. Não unificar contratos por conversão automática. [Ponte experimental](GRAPHICS_EFFECT_COMPOSITION.md) compõe as prévias nativas em RGBA e preserva seus recibos; não inventa mapas de efeitos. Testes escritos, homologação pendente.
