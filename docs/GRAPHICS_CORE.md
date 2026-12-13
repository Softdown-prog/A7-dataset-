# A7 Graphics Core — etapa 1
Novo contrato experimental A7_GRAPHICS_SCENE_V1, separado dos contratos de dataset e volume. Python CPU, sem modelos ou APIs externas. Skia-Python é opcional, explícito e não substitui Pillow nos caminhos existentes.

## Uso
Instale `python -m pip install -r requirements-graphics.txt -r requirements-panel.txt` em um ambiente separado. Em Linux, as bibliotecas nativas de GL/EGL/fontconfig podem ser necessárias mesmo no modo raster CPU; consulte https://skia-python.github.io/skia-python/install.html. O Dockerfile atual e as dependências padrão não são modificados nesta etapa. Não há fallback silencioso de Skia para outro rasterizador.

Abra o painel Flask existente, conecte e use o estudo de escudo ou cole uma receita. API autenticada:
- GET /api/v1/capabilities → graphics_core (disponibilidade do backend).
- GET /api/v1/graphics-example → estudo original, sem imagens externas.
- POST /api/v1/graphics-preview → cena completa; devolve PNG RGBA em base64, hashes, bounding box, backend e flags de revisão.

Python: `from a7_dataset.graphics_core import preview; from a7_dataset.graphics_core.examples import shield; result = preview(shield())`.

## Semântica
Canvas quadrado 32–1024 px, X direita e Y baixo, coordenadas normalizadas (0..1 corresponde ao canvas; pontos de controle podem sair dele). M/L/Q/C/Z; contornos fechados para preenchimento e clip. Fill rule even_odd (padrão) ou winding. Gradientes lineares e radiais em coordenadas do canvas, stops RGBA8 ordenados de 0 a 1; clamp. Traço com largura em pixels de saída, junções e extremidades arredondadas. Clip opcional even_odd. Composição source-over de trás para frente, opacidade aplicada depois de preencher e contornar cada camada. O PNG é transparente fora do desenho. Não há iluminação física ou mapa de profundidade neste contrato.

Camadas kind foundation recebem em geometry uma camada existente A7_FOUNDATION_COMPOSITION_V1, rasterizada pelo motor antigo em 1x; pode ser intercalada com as novas camadas path. A opacidade externa é adicional à opacidade do legado. Não reinterpreta nem altera receitas antigas; não promete paridade com composição antiga em 4x. Os limites da API síncrona (128 camadas, 4096 comandos vetoriais, 64 Mi pixel-camadas) são orçamento de prévia, não quotas de treinamento; trabalhos maiores precisam de processamento assíncrono futuro.

Hash SHA-256 da cena JSON canônica e bytes PNG. Reprodutibilidade esperada apenas no mesmo ambiente de dependências. Não persistir, gerar corpus, treinar, publicar ou promover automaticamente. Nenhuma aprovação artística implícita.

## Próximas etapas
1. Homologar backend em ambiente CPU, comparar render e memória.
2. Pintura e operações vetoriais (path boolean, offset, stroke variável, máscaras nomeadas).
3. Materiais e acabamento: tecido, cristal, metal, madeira, superfícies viscosas.
4. Adaptador do motor volumétrico com identidade e alinhamento de mapas; não inventar profundidade a partir de gradiente.
5. Estudos originais de escudo, túnica, cajado e criaturas; comparar revisões e validar visualmente antes de gerar corpus.

## Encaixe rígido de peças

POST autenticado `/api/v1/graphics-attachment-preview` recebe um pedido
`A7_GRAPHICS_ATTACHMENT_V1` com:

- `scene`: a cena vetorial original.
- `parent_layers`: IDs das camadas da mão/antebraço. Pode incluir palma
  atrás e dedos na frente.
- `child_layers`: IDs das camadas da ferramenta. Os conjuntos devem ser
  disjuntos, não vazios e conter apenas camadas vetoriais `path`.
- `socket` e `plug`: coordenadas normalizadas do encaixe na mão e no cabo.
  O cabo é transladado até alinhar seu ponto à mão.
- `pose`: `{"rotation_deg":-12,"translation":[0.012,-0.008],"pivot":[0.24,0.48]}`.
  Rotação positiva é horária; o pivô é opcional (padrão: `socket`).
  A mesma rotação e translação movem os dois conjuntos.

A resposta tem o mesmo contrato de prévia do Studio, com a receita
transformada, PNG e o ponto final em `attachment.anchor`. A ordem de
pintura, os IDs, o orçamento e as camadas não selecionadas são preservados.
Contornos, recortes e gradientes acompanham a peça; não se rasteriza nem se
achata a ferramenta para encaixá-la. Reaplique cada pose à cena-base para
evitar acumular transformações. A API não altera ou salva a cena original.
Os pontos são declarados pelo autor. O encaixe não detecta mãos nem resolve articulações.

## Edição e retomada

O painel aceita cenas e montagens JSON. O exemplo de cristal usa a cena de escudo
com um encaixe explícito. Altere o ângulo e renderize de novo para comparar as
duas revisões na escala original, 64 ou 96 px. A redução no navegador serve para
inspeção. O PNG baixado mantém a resolução original. O traço no Studio é medido
em pixels e a geometria usa coordenadas normalizadas.

A resposta de encaixe contém o pedido de origem em `attachment.request` e seu
SHA-256 canônico em `attachment.request_sha256`. Guarde o JSON editável para
retomar a montagem. A receita em `recipe` já contém a transformação aplicada.
As últimas 12 prévias ficam em memória na aba e são descartadas ao reconectar
ou recarregar. Restaurar uma revisão recupera o pedido para nova validação.

O alvo Docker opcional `graphics` instala Skia e suas bibliotecas nativas e
renderiza o estudo de escudo durante a construção. O alvo padrão continua
`generator`. O painel requer `--root` e a variável `A7_PANEL_TOKEN`.

## Passes de renderização planejados

[Backlog MAP-01 a MAP-10](RENDER_PASSES_PLAN.md): albedo sem luz, normal, profundidade de câmera (distinta de altura), emissive e máscaras semânticas. Integrar primeiro aos dados geométricos existentes e depois às superfícies declaradas do Studio; não inferir mapas físicos a partir de gradientes pintados. Planejamento apenas, sem mudanças nos contratos atuais.

Primeiro adaptador de passes disponível no motor analítico legado: [A7_RENDER_PASSES_V1](RENDER_PASSES_V1.md). Não confundir com suporte às cenas vetoriais do Studio; essa integração é pendente.

## Superfícies para render passes

[A7_GRAPHICS_SURFACES_V1](GRAPHICS_SURFACES.md) adiciona declarações independentes à cena vetorial sem alterar o contrato V1. O backend calcula mapas alinhados de pigmento, normal, altura, emissão e IDs a partir da geometria e propriedades autorais, não dos pixels iluminados. API experimental; UI e integração com encaixes pendentes.

O contrato A7_GRAPHICS_SURFACES_V2 adiciona relevos analíticos locais (domo, dobra e ondulação), com normais por derivadas e exemplo de túnica; ver [superfícies](GRAPHICS_SURFACES.md). V1 continua disponível.

A7_GRAPHICS_SURFACES_V3 acrescenta sete padrões de pigmento determinísticos e editáveis ao albedo, preservando V1/V2 e a imagem beauty. [Contrato](GRAPHICS_SURFACES.md). Iluminação diagnóstica e propriedades físicas ficam separadas.

[Iluminação diagnóstica V1](GRAPHICS_LIGHTING.md): prévia CPU derivada dos mapas, luz direcional e pontual e propriedades por material. Não altera o beauty nem os contratos de superfície.

O painel inclui um inspetor de superfícies/iluminação com controles de material, seleção de canais e downloads nativos. [Uso e API](GRAPHICS_LIGHTING.md#inspetor-no-painel-flask). Sem homologação de execução.

[Pacote ZIP estático de revisão](GRAPHICS_BUNDLE.md): exportação verificável dos passes e iluminação pelo Studio, sem persistência ou promoção.

[Ponte de efeitos Drawing Lab](GRAPHICS_EFFECT_COMPOSITION.md): composição opt-in de efeitos RGBA com beauty/lit, preservando os mapas originais e sem atribuir geometria fictícia às transparências.
