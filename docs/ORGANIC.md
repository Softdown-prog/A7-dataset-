# V0.7.5 — superfícies orgânicas independentes de jogo

A7_ORGANIC_RECIPE_V1 é um contrato separado das primitivas/objetos históricos. Sem mudança de fórmulas antigas, pesos ou pins do Asset Forge. Quatro famílias originais: rock_round e leaf_lance em train; leaf_round em validation; rock_faceted em test. A divisão é por fórmula, não por estilo ou seed. O teste reservado não deve ser usado para calibrar modelos. Cores, luz, proporções e detalhes parametrizados, sem perfil Terrania ou cópia de imagem.

Pedras: fronteira radial com harmônicos, relevo arredondado/facetado, microvariação analítica e sulco irregular, máscara de material secundário (ex.: musgo). Folhas: largura afilada variável, nervura central e laterais, ondulação de margem, curvatura e relevo. A cobertura de accent é um limiar de campo, não porcentagem raster garantida. Não há física, malha 3D, mosaico de textura externa, floresta ou aprendizado nesta versão.

Campos exatos: schema,family,size (64..256),rx,ry,depth,angle (rad),phase,irregularity,detail,color,accent,accent_coverage,light (unitário z>0),ambient. Coordenadas normalizadas [-1,1], x direita y baixo. Validação de domínio explícita e sem resize ou fallback. Relevo com normais derivadas do gradiente, luz direcional e albedo independente. PNG RGBA de alpha binário, mask L, depth uint16 relativo à profundidade declarada, normal RGBA, materials L (0 fundo, 1 base, 2 secundário), albedo RGB. Recolorir ou alterar coverage não muda geometria. O canal de materiais não é mapa de partes anatômicas.

```sh
python -m a7_dataset.organic_batch --count 24 --seed 729 --size 96 --review --output out/organic
```

Batch JSONL por split com receitas, proveniência, hashes e PNGs; falha em duplicatas ou clipping, sem sobrescrever. --recipes-only ainda valida raster. --review gera folha de até 12 amostras exclusivamente de treino, não é limite do corpus. API POST /api/v1/preview aceita a receita orgânica explícita e retorna mapas com commands=null; não existe conversão lossless para A7_DRAW_COMMANDS_V1 nesta etapa. Editor/presets dedicados, integração gerenciador e pedido público de render ainda não implementados. CI gera 12 candidatos sintéticos e publica somente a folha de treino e metadados; não promove para treino/arte. Próximo: revisão visual, casca, raízes e agrupamento orgânico de folhas, depois exportador vetorial e avaliação contra baseline. Sem treino na VPS ou alteração de infraestrutura.

## Auditoria independente de lotes

```sh
python -m a7_dataset.organic_audit out/organic
python -m a7_dataset.organic_audit out/organic out/organic-2
```

Valida manifesto, contagens, split por família, hashes de receita e raster, mapas completos e reprodução dos PNGs no mesmo ambiente NumPy/Pillow. Detecta duplicatas exatas entre lotes, inclusive recipes-only. Não altera arquivos, não aprova treino ou arte. O relatório é JSON; falhas retornam código 2. A comparação de bytes exige ambiente compatível com o gerador. Não é uma medida de similaridade perceptual ou revisão artística.
