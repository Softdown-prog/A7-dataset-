# Consolidação temporal — auditoria V1

A auditoria manual A7_EFFECT_TEMPORAL_REVIEW_V1 não aprova arte, treino nem runtime. Reutiliza os renderizadores existentes (isolado Pillow ou composição Graphics Core/Skia CPU), sem reamostrar, sem alterar pixels ou parâmetros e sem persistir prévias. A exportação isolada agora valida a topologia de todos os quadros amostrados e dos endpoints antes de renderizar; para loops, exige igualdade exata das cenas em t=0 e t=1. Não garante suavidade da passagem do último quadro exibido para o primeiro.

```sh
python -m a7_dataset.effect_review --family water
python -m a7_dataset.effect_review --family fire --composite
python -m a7_dataset.effect_review --clip clip.json
```

JSON em stdout. Para clip composto, usar --composite. Reporta IDs estáveis, quadros únicos por hash de pixels premultiplicados em inteiro (RGB oculto sob alpha zero não conta), quadros vazios, repetidos, contato com bordas, bbox semiaberta e massa de alpha em pixels equivalentes opacos. Delta visual: média absoluta de quatro canais sRGB premultiplicados, normalizada por 65025, somente na união de pixels com alpha > 0. É uma métrica diagnóstica, não perceptual nem radiométrica. Registra deltas adjacentes e o salto final→inicial apenas em loops; razão pela mediana adjacente é null quando a mediana é zero. Contato com bordas pode ser intencional; quadros repetidos também. Nenhum limiar artístico automático. Em composição analisa effects, composite, effect_emissive, visible_effect_emissive e base_relit separadamente.

Mede tempo de preparação, tempos de geração de quadros, bytes PNG por canal e tempo total, no ambiente que executa a auditoria. Não mede pico de RSS, nem tempo de rede/browser. Conserva apenas primeiro/anterior e temporários por canal, sem carregar todas as imagens simultaneamente. Não são resultados da VPS por padrão.

## Evidência desta revisão

Módulo effect_quality.py testado isoladamente em NumPy 2.3.5: 16 verificações sintéticas (quatro cenários × 32,96,256,512 px). Casos: RGB invisível não altera identidade; salto deliberadamente abrupto detectado numericamente; quadros vazios e borda detectados, sem seam em não-loop; dimensões divergentes rejeitadas. Git blob SHA-1 do módulo local: c4baa9ec30da39f3edd8ef2d461cf6ef5e04e06b. Sem clone completo (DNS indisponível) e sem Skia/Flask. Os novos testes integrados e auditoria dos presets reais não foram executados nesta sessão. Homologação visual e benchmarks VPS pendentes. Sem CI, treinamento ou deploy.

## Consolidação temporal 2 — presets realmente rasterizados

Base: 2f3b9a43bd50f07cd36e8e6dddb22b59838c9151. Cinco presets, 12 quadros, 96×96, 100 ms/quadro. A simetria dos picos em t=.5 repetia cinco quadros em fogo, fumaça, gosma e orbe. Testados pares de posições de pico em {.42,.46,.50,.54,.58}, descartando pares iguais, 20 variantes por família (960 quadros exploratórios). Selecionadas variantes com 12 quadros visualmente distintos, sem vazios/bordas, minimizando o pior aumento relativo de seam/max delta. Água mantida intacta. Alteração exclusiva em example(): turbulência de fogo/fumaça em .46, viscosidade da gosma em .46 e tensão em .54, core do orbe em .46. Valores, seeds, dimensões, IDs, renderizador e contratos não mudam; receitas anteriores explícitas permanecem válidas.

Comparação final de 120 quadros reais, 60 antes e 60 depois, via temporal.preview + Quality:

| Família | Únicos antes→depois | Seam antes→depois | Maior delta antes→depois | Mediana preview final (ms) |
| --- | --- | --- | --- | --- |
| Fogo | 7→12 | .01864413→.01864175 | .05426021→.05440093 | 5.24 |
| Fumaça | 7→12 | .00284974→.00282099 | .00818814→.00821494 | 7.97 |
| Água | 12→12 | .00690907→.00690907 | .00707702→.00707702 | 8.54 |
| Gosma | 7→12 | .00516783→.00478863 | .01148694→.01160292 | 4.24 |
| Orbe | 7→12 | .01026806→.01013419 | .03368470→.03383420 | 6.60 |

40→60 quadros únicos somados. Sem quadros vazios ou contato com bordas em ambos; endpoints iguais e topologia estável. Primeiro PNG de cada família idêntico; todos os PNGs de água idênticos. Maior aumento relativo do delta adjacente 1,01%; não significa aprovação visual ou qualidade de movimento em produção. Tempos de amostras locais, não benchmark de VPS nem ganho de desempenho.

Regressão test_effect_preset_continuity.py: 1 unittest, 5 subcasos, 120 quadros; executado localmente em 1,083 s, OK. Tolerância de regressão de 5% para seam e delta máximo desses presets, não limiar artístico universal. Ambiente Python 3.13.5, NumPy 2.3.5, Pillow 12.3.0. Sem clone integral (DNS), Skia ou Flask. Arquivos recuperados via conector e reconstruídos byte a byte; Git blob SHA-1 conferidos:

- drawing_lab.py: 664221f80608f796ccf79c7af368f36173835cf1
- drawing_fire.py: e9844e62dec900d424f122ff72a281f629fac8b2
- drawing_smoke.py: db5f6ad95719e060763a7b2238b4bbb36ab7e640
- drawing_water.py: 4ee2f5388061192e5ceb4eb5f899ca9d16c161c1
- drawing_slime.py: a70f780ba4fcbafac9b7a4c1ecea9a5d775ed8ed
- drawing_orb.py: 399665cb0780f7aca49a34d1e28a7d2111fffc7a
- effect_quality.py: c4baa9ec30da39f3edd8ef2d461cf6ef5e04e06b
- drawing_effect_animation.py original: 0716853e3abbd1e1338f632b15193b7003abb958; candidato: 07689654f7d609869a40f6e88ab6a4603a807415
- teste candidato: 598cf0403fae9f51897d635e57f97b0ffd6539a4

Apenas a função tone de drawing_material.py foi copiada literalmente para um adaptador local mínimo (resto do módulo não usado pelos operadores). Nenhuma substituição de rasterizador ou geometria. Resultados limitados a efeitos isolados, sem homologação do pacote completo, combinação com Skia, iluminação, Flask, browser ou atlas. Inspeção da folha confirma estudos estilizados simples; não são sprites finais de produção. Sem CI, treino, deploy ou aprovação.

## Consolidação temporal 3 — composição de gradientes limitada à região

Base 0c0f3884720c97fa6a2ac97fd835e98830eb5111. A prévia passa a compor cada gradiente somente no bbox da máscara original (sem mudar rasterização, coordenadas globais, interpolação, alpha ou antialias 3x/LANCZOS). styled_fill mantém retorno de imagem inteira para outros consumidores. Mantém uma única máscara de recorte reutilizável para listas consecutivas iguais de referências; cache local à prévia, sem estado global. Não altera preenchimentos sólidos, contornos, receitas ou TypeScript. Máscara L de tamanho integral continua necessária para preservar o comportamento de rasterização Pillow. Não há medição de RSS.

Comparação da resposta completa de preview (incluindo PNG codificado, hashes, cena e TypeScript) entre o módulo original e candidato: 100 cenas dos cinco efeitos, quatro tempos por família e cinco resoluções com geometria escalada (32, 70, 96, 256, 512); mais 40 cenas pseudoaleatórias com recortes intersect/subtract, formas fora do canvas, referências invisíveis, opacidades reduzidas, gradientes e strokes. 140/140 respostas idênticas. Microbenchmark alternado, quatro execuções por família/versão em cada resolução (20 amostras por versão/resolução, cena do quadro 9):

| px | Mediana anterior ms | Mediana candidata ms |
| --- | --- | --- |
| 32 | 1.994 | 1.723 |
| 70 | 3.655 | 3.176 |
| 96 | 5.223 | 4.700 |
| 256 | 34.978 | 27.900 |
| 512 | 133.535 | 106.763 |

Tempos locais de preview completo, não garantia de aceleração em outra máquina ou carga. Novo teste de regressão de composição integral vs região, 20 cenas reais, 16 cenas pseudoaleatórias e teste de reutilização de recorte da água (uma chamada). Executados os três testes novos e o teste anterior de continuidade: 4 unittest OK em 2,375 s. Subconjunto local já reconstruído da etapa anterior, Python 3.13.5, NumPy 2.3.5, Pillow 12.3.0, adaptador mínimo da função tone; sem pacote integral nem Skia/Flask. SHA Git blob original drawing_lab.py 664221f80608f796ccf79c7af368f36173835cf1, candidato 14f95ed19e97b4117e387878c0fc9f74fbf7fd2c; teste 17ea6e8ba0fe8f7ba36ec1441cec198f700963b9. Sem CI, treino ou deploy. Próximo: custo de sólidos/strokes e auditoria da composição integrada.

## Consolidação temporal 4 — preenchimentos sólidos e contornos regionais

Base 78bec689f27d2976230f87b76cedd6af753fe0cd. A prévia aloca um tile RGBA limitado pelo bbox inteiro dos pontos para sólidos e por bbox expandido conservadoramente (largura do stroke + 2 pixels supersampled) para contornos. Recorta aos limites do canvas, traduz pontos inteiros, preserva primitivas Pillow, joins arredondados, ordem source-over, alpha, máscara de recorte e antialias 3x/LANCZOS. Ignora tiles sem área ou com alpha quantizado zero. Não altera receitas, gradientes, código TypeScript, renderizador Skia ou contratos.

Comparações da resposta completa contra a versão anterior: 100 cenas dos cinco efeitos, quatro tempos e cinco resoluções; 40 cenas pseudoaleatórias com gradientes, recortes e strokes; 80 cenas adicionais com retângulos, elipses, polígonos e Bézier, contornos até 64 px, elementos fora do canvas e clips intersect/subtract; mais uma cena de 96 elementos pequenos com stroke. 221/221 respostas idênticas, incluindo bytes PNG, hashes e TypeScript. Testes permanentes adicionam 20 cenas de sólidos e contornos e uma cena esparsa à referência full-canvas. Seis unittest locais OK em 4,247 s (cinco de paridade raster + regressão de continuidade).

Microbenchmark alternado de preview completo dos efeitos (20 amostras por versão/resolução):

| px | Mediana anterior ms | Mediana candidata ms |
| --- | --- | --- |
| 32 | 2.316 | 2.110 |
| 70 | 3.700 | 3.989 |
| 96 | 4.933 | 4.791 |
| 256 | 29.972 | 26.671 |
| 512 | 96.766 | 93.064 |

Há regressão de tempo observada em 70 px; não se afirma ganho universal. Cena esparsa sintética: canvas 512², 96 retângulos/elipses de 12×18, stroke 2 px, seed 21; oito repetições alternadas por versão, medianas 679.537→96.134 ms (7,07×; redução 85,85%). Resultado completo idêntico. Em dois processos Linux separados (cinco previews da mesma cena por processo), ru_maxrss 143104→120684 KiB (139,75→117,86 MiB; redução 15,67%); inclui Python, imports e buffers, não isola alocação do rasterizador. Medições locais e específicas, não benchmarks da VPS; sem garantia de ganho em cenas densas ou em outras versões Pillow.

Subconjunto local da etapa anterior, Python 3.13.5, NumPy 2.3.5, Pillow 12.3.0, adaptador literal mínimo da função tone. Git blob original 14f95ed19e97b4117e387878c0fc9f74fbf7fd2c, candidato 77787122250164b66ea0149d45077838ce966857; teste 4d3e6575e12089a518705be423c04acdcafed512. Sem clone integral, homologação Skia/Flask, CI, treino ou deploy. Próximo: consolidar auditoria de composição integrada e avançar movimento orgânico sem comprometer paridade dos contratos existentes.

## Consolidação temporal 5 — auditoria semântica da composição

O comando manual effect_review --composite agora verifica os dez canais V3 por quadro: formato e recibos PNG, identidade da base, alpha da base iluminada e da emissão, cobertura de oclusão recalculada a partir de IDs nativos, contribuição visível, pigmento emissivo visível e composição source-over nas duas ordens. Rejeita inconsistências mesmo quando o SHA256 do PNG alterado foi recalculado. Sem proxies ativos, exige base_relit idêntico à base. Com proxies ativos, verifica apenas a presença do recibo de iluminação e a cobertura, não recalcula o shader. O campo composition_integrity contém diagnósticos por quadro; isolado retorna null. O tempo de render exclui a auditoria, o tempo total inclui. Não modifica os renderizadores, a API do painel, os PNGs ou as receitas.

Evidência local: 3 unittest em 1,019 s, OK. 20 quadros reais dos cinco presets Drawing Lab de 96 px, duas ordens de composição sobre uma base sintética com dois IDs e alpha parcial (40 composições de referência). Em quatro resoluções (32,96,256,512), quatro controles válidos e 36 alterações de canais com hash recalculado, todas rejeitadas. Cinco casos de metadados inválidos também rejeitados. As composições de referência foram construídas em Pillow/NumPy, não pelo motor Skia; a emissão da referência é sintética e não testa o shader. Subconjunto local existente (Python 3.13.5, NumPy 2.3.5, Pillow 12.3.0; adaptador literal mínimo tone). Blobs testados effect_integrity.py cbf4d929151d02fc58514bc006d394f59e10256a e test_effect_integrity.py cf9af054e9f7617c3918fe4f7634ecc226d36bda. Teste separado da auditoria integrada real adicionado, ainda não executado (Skia/Flask ausentes e clone integral bloqueado por DNS). Não constitui homologação visual, verificação independente da iluminação ou prova de autenticidade dos hashes. Sem CI, treino, deploy ou promoção.
