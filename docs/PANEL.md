# V0.6.6 — painel local e API de agentes

Prioridade definida pelo proprietário: não exigir experiência artística. Agentes podem preparar receitas completas em JSON; o operador escolhe modelos prontos, confere a prévia, ajusta campos e exporta receita. O painel e agentes usam a mesma API versionada. Sem APIs externas, LLM incorporado ou interpretação livre de prompts nesta versão.

Iniciar explicitamente com A7_PANEL_TOKEN forte (mínimo 24 caracteres) no ambiente, sem gravá-lo no Git. `python -m a7_dataset.panel --root /data/library --port 8765`. Somente loopback 127.0.0.1; acesso remoto por túnel SSH autorizado. Não publicar porta externamente nem remover autenticação. Dentro do Docker o loopback pertence ao container; integração de acesso/implantação requer definição do operador, não foi alterada. Imagem generator permite preview/generate; executar treino requer imagem training. Não inicia worker ou treino no boot. O token não é armazenado pelo frontend; todas APIs exigem Authorization: Bearer TOKEN. HTML/JS/CSS estáticos não contêm dados privados. Sem CORS. API para biblioteca local confiável, não multiusuário.

GET /api/v1/capabilities: perfis, presets por família de treino e coordenadas; GET catalog e jobs, jobs/ID. POST preset com {"profile":"objects-v2","family":"sword","seed":729,"size":96}. POST preview com {"recipe":RECEITA}. Retorna receita, hash, comandos quando aplicável, PNG e mapas em base64 com hashes. Valida com renderer/codec original, sem gradiente simulado. Anatomia usa assemble diretamente e retorna máscara/partes; mapas completos disponíveis no gerador de lotes. Presets excluem famílias oficiais reservadas; prévia manual é isolada, sem acesso a test.jsonl ou pesos. Editor permite ajustar centros de partes (primitivas isoladas continuam centradas pelo contrato), raios, relevo e ângulo. Se contato/âncora não for válido, rejeita. Ainda não tem arrastar pontos, recalcular contatos, edição de luz/material por controles ou IK. JSON completo pode ser editado. Exporta receita local pelo navegador, não adiciona ao treino.

POST jobs com {"id":"job-001","request":{"operation":"generate","parameters":{"name":"a","kind":"anatomy","count":1000,"recipes_only":true}}}. Train usa {"operation":"train","parameters":{"dataset":"a","run":"model-a","epochs":25}}. POST cancel/recover com {"id":"job-001"}. POST run-next com {"confirm":true} inicia um job explicitamente e aguarda conclusão; outro cliente pode consultar GET jobs durante a execução. O painel atualiza o progresso enquanto aguarda. Desconexão do cliente não é cancelamento. Cancel só para queued. Não há timeout de treinamento novo; proxy/túnel pode ter limites próprios. Sem execução de shell arbitrária. Limite de 1 MiB por pedido JSON é de formato HTTP, não de recursos de treino. Exceção restrita: cenas completas do Drawing Lab (POST drawing-lab/preview e drawing-lab/sessions) admitem até 32 MiB.

A geração enfileirada usa os geradores existentes, não a receita customizada. Próximos passos: biblioteca versionada de receitas autorais aprovadas, variações a partir delas com isolamento de splits, editor por arraste, validação semântica/visual, integração de acesso para agentes e implantação autorizada na VPS. Não promover dados/pesos automaticamente. Smoke usa servidor HTTP local e fixture pequena, não VPS.

V0.7.0: geração possui seletor de perfil independente, incluindo appearance-v1. O painel pode selecionar treino de aparência concluído do catálogo e enviar body (receita anatômica explícita), style, run, report_sha256 e weights_sha256 para POST /api/v1/appearance-inference. Valida hashes do recibo e artefatos, extrai rig do body e prevê outfit, tenta renderizar sem fallback. Se raster falhar, preserva diagnóstico e JSON sem PNG candidato. Nunca usa arquivo de teste nem grava resultado no corpus.

## V0.7.1 — migração Flask + Jinja2

Instalar `python -m pip install -r requirements.txt -r requirements-panel.txt`. O comando anterior continua válido. Templates em `a7_dataset/panel_templates/` (base, index e parciais), CSS/JS nativos em `panel_ui/`. Rotas e validações existentes preservadas, API v1 e token Bearer mantidos. O painel usa Flask 3.1.3 e Jinja2 3.1.6; dependências transitivas resolvidas pelo pip. Não há Node, Angular, React, ORM ou Alembic. Os targets Docker existentes incluem as dependências do painel, sem alterar entrypoints. O núcleo CLI continua sem importar Flask.

Factory `a7_dataset.panel:create_app` aceita root/token ou A7_PANEL_ROOT/A7_PANEL_TOKEN. O CLI local usa servidor de desenvolvimento apenas no loopback, sem debugger/reloader; não é configuração de produção. Uma implantação WSGI atrás do proxy requer configuração autorizada de SCRIPT_NAME/Host e servidor de produção. Não confiar automaticamente em cabeçalhos X-Forwarded. Nenhuma mudança na VPS nesta versão.

Templates resolvidos a partir do pacote, autoescape HTML e StrictUndefined; nenhuma string fornecida pelo usuário é compilada como template. URLs dos assets via url_for e prefixo de API via request.script_root, sem caminho absoluto do host. O código JS existente permanece nativo. A versão é renderizada no cabeçalho. Pedidos JSON acima do orçamento da rota retornam 413 (1 MiB em geral, 32 MiB apenas nas duas rotas de cena integral do Drawing Lab e 2 KiB no model-chat); inválidos 400, rota desconhecida 404. Não altera esquema SQLite, datasets ou pesos. Testes de regressão verificam autenticação, prévias, fila, assets, montagem sob SCRIPT_NAME e bytes do SQLite preservados em leitura. Não reproduz um erro histórico não identificado; cobre os riscos de mudança de diretório, caminhos/templates e banco. Quatro direções ficam para a próxima etapa.

V0.7.4: laboratório de quatro direções e endpoint autenticado /api/v1/directional-preview; ver [DIRECTIONAL_REVIEW.md](DIRECTIONAL_REVIEW.md). Operação de revisão sem gravação.

Para o MCP instalado e a consulta de evidências privadas, consulte [MCP.md](MCP.md). A API v1 autenticada do Flask não equivale ao transporte MCP; manter separadas as permissões de leitura e operação.

V0.7.5: POST /api/v1/preview aceita A7_ORGANIC_RECIPE_V1 explícito, com mapa materials/albedo e commands=null. Sem preset ou editor visual dedicado ainda.

### Exportação de uma composição

Use um preset de objetos ou cole uma receita composta válida na área de estúdio.
A composição continua usando o renderer existente, com ordem de pintura e
validação de contato, recorte e oclusão. Na resposta de `POST /api/v1/preview`,
`maps.parts` é o mapa de rótulos visíveis: 0 no fundo, 1..N na ordem de
`recipe.parts`. Para objetos compostos, `maps.part-1` a `maps.part-N` são
PNGs binários das regiões **visíveis** de cada peça; não incluem áreas cobertas.
O PNG e os mapas permanecem no mesmo quadro, sem redimensionamento.

No estúdio, **Baixar PNG selecionado** salva a imagem ou o mapa escolhido.
**Exportar receita e imagens** salva um JSON `A7_PANEL_PREVIEW_BUNDLE_V1`
com a receita, o sprite e os mapas em Base64 e seus hashes SHA-256.
**Exportar receita validada** continua salvando só a receita.
Todos os downloads revalidam o JSON atual. Nenhum deles adiciona amostras ao
dataset, enfileira treinamento ou aprova a arte. Esta etapa não cria um preset
de cajado nem adiciona curvas livres ou soquetes novos ao renderer.

### Redimensionar uma peça com encaixes

Em **estudo-de-encaixes → staff-study**, gere a prévia e selecione a haste.
Em **Redimensionar sem soltar os encaixes**, mude o raio Y de 0,47 para 0,57
e aplique. A coroa e o orbe acompanham o ponto de contato da haste,
preservando as dimensões e orientações das peças descendentes.
O estudo tem geometria simples e não faz parte de perfis de geração ou treino.

O mesmo controle aceita objetos V2 com contatos válidos. A API autenticada
`POST /api/v1/resize-attached` recebe
`{"recipe": <objeto V2>, "part":"haste", "radii":{"ry":0.57}}` e devolve
a receita ajustada e a prévia no formato usual. Os raios são normalizados
e aceitam apenas `rx` e/ou `ry`. O contato de entrada da peça é mantido;
os contatos de saída seguem a escala no espaço local e são arredondados
para um pixel válido a até dois pixels do ponto calculado. Se não houver
contato nessa vizinhança, houver recorte ou uma peça ficar invisível, o
pedido falha sem alterar a receita anterior ou escrever na biblioteca.
Curvas livres, giro global e aprovação de arte não fazem parte desta etapa.

## Prévia volumétrica de animação (API v1)

`POST /api/v1/volume-animation-preview` usa a autenticação Bearer existente.
Aceita `{"recipe": RECEITA, "clip": CLIP, "size": 96}` e, opcionalmente,
`"mask_spec": ESPECIFICACAO`. Enviar objetos JSON explícitos, com os contratos
A7_VOLUMETRIC_V1, A7_VOLUME_RIG_V1 e A7_VOLUME_CLIP_V1. A API não lê caminhos
enviados pelo cliente. Um clip por pedido, tamanho nativo 32–1024 px, padrão
96 (canvas, não altura da silhueta). Os limites do motor e do formato HTTP
continuam válidos. GET capabilities anuncia esta operação separadamente
dos perfis de treino.

A resposta A7_PANEL_VOLUME_ANIMATION_PREVIEW_V1 contém manifest, input_sha256,
spritesheet, overview e bundle. Cada artefato contém base64, sha256, bytes e
media_type. O ZIP inclui inputs/recipe.json, inputs/clip.json,
inputs/request.json, opcional inputs/mask_spec.json e todos os arquivos
exportados em preview/ (os caminhos do manifesto são relativos a preview/).
A renderização é síncrona, usa CPU e diretório temporário exclusivo, removido
ao terminar ou falhar; não altera a biblioteca, SQLite, fila ou modelos.
O ZIP e a resposta Base64 usam memória proporcional ao resultado; máscaras
numerosas e tamanhos grandes podem ser caros. Não há redução automática.
O laboratório de animação está disponível na página do painel. A comparação antes/depois está disponível em uma seção própria. Sem aprovação artística, treino ou promoção automática.

### Controles do estúdio de animação

Conecte-se com o token existente. Em Estúdio de animação volumétrica, carregue
ou cole uma receita com rig e um clip JSON ou uma lista de clips. Selecione
o movimento pelo ID, configure o canvas por quadro (96 px por padrão) e
ative as máscaras somente se fornecer a especificação correspondente.
O formulário envia um único clip à API autenticada, sem iniciar jobs.
Os campos ficam bloqueados durante a renderização; edição posterior limpa
a prévia anterior. A interface exibe o GIF real e o manifesto, sem aprovação.
O limite de formato HTTP de 1 MiB é verificado no navegador e no servidor;
o motor mantém sua faixa nativa de resolução, sem redução de qualidade.
A interface aceita arquivos locais: não depende de examples/ estar copiado
no Docker. Não instala presets no servidor.

### Inspeção e download

Após gerar, o painel exibe o GIF e a spritesheet RGBA original com rolagem
em tamanho nativo. Selecione uma direção e um quadro (ou anterior/próximo)
para inspecionar o recorte do atlas pelo manifesto, sem nova chamada ao
motor. Os botões baixam os bytes originais do PNG, GIF e ZIP; o manifesto
JSON é exportado separadamente. O ZIP contém os PNGs individuais originais
e máscaras opcionais. A inspeção por canvas não constitui um novo PNG
original. O painel confere a estrutura do manifesto, dimensões do atlas
e tamanho Base64; SHA256 vem do servidor, não é recalculado no navegador.
O ZIP permanece em memória até alteração de parâmetros ou nova renderização.
Se o navegador não conseguir decodificar um atlas muito grande, a inspeção
fica indisponível, mas os downloads continuam disponíveis. Não há redução
automática da resolução. A comparação antes/depois usa uma operação separada.
Sem deploy ou homologação.

### Comparação de animações (API v1)

`POST /api/v1/volume-animation-compare` é anunciado em
`GET /api/v1/capabilities`, campo `volume_comparison`. Requer Bearer token
e o mesmo orçamento HTTP de 1 MiB. Exemplo de estrutura de pedido:

```json
{"before":{"recipe":{},"clip":{}},"after":{"recipe":{},"clip":{}},"size":96}
```

Substitua os quatro objetos vazios por receitas volumétricas com rig e clips
válidos. Cada pedido compara um único movimento, com ID, loop, número e
duração de quadros iguais nas duas revisões. A resolução original permanece
32–1024 px, padrão 96. Nenhum caminho de arquivo vindo do cliente é aceito.

A resposta `A7_PANEL_VOLUME_ANIMATION_COMPARISON_V1` contém `clip_id`,
`report` (relatório completo), `input_sha256` e artefatos `board`
(PNG de comparação), `metrics` (JSON original) e `bundle` (ZIP), com base64,
sha256, bytes e media_type. O ZIP inclui inputs/before e inputs/after
(receitas e clips), inputs/request.json e comparison/ (relatório, prancha,
PNGs individuais, spritesheets RGBA, GIFs e PNGs RGB565 simulados de ambas
as revisões). O relatório usa o cronograma de apoios completos do candidato
para ambos os lados, em coordenadas da malha in-place; ausência de observação
de alvo do tornozelo é null, não zero. O tempo de CPU é observacional.
O limite de 1.000.000 bytes é medido separadamente no RGBA e no RGB565
simulado; não é imposto nem implica aprovação gráfica. A prancha usa
miniaturas de até 96 px, sem alterar os originais. Operação síncrona,
temporária e isolada, com uso de memória proporcional aos artefatos.
Sem gravação no dataset, treino, promoção ou deploy. A interface da comparação utiliza a mesma API.

### Comparação visual no painel

Conecte-se, abra Comparação de animações e importe ou cole as duas receitas
e os respectivos clips individuais. O botão Copiar seleção do estúdio copia
a receita atual e o movimento selecionado para o lado escolhido, sem
renderizar nem alterar o original. Escolha a resolução e compare. O painel
rejeita timelines diferentes, bloqueia os dois envios volumétricos
simultâneos na mesma página e invalida resultados após editar entradas.
Não existe bloqueio global entre clientes. Exibe a prancha original,
tabela antes/depois/variação, contagens de observações e ocorrências,
tamanho RGBA/RGB565 e tempos de CPU. Valores sem observação explícita
de alvo/apoio são mostrados como Não medido; demais máximos zero não
implicam prova de ausência de erro. O relatório completo e os hashes
são exibidos sem modificar os valores originais. Downloads de PNG,
JSON de métricas e ZIP usam os bytes fornecidos pela API (contagem de
bytes verificada, SHA256 não recalculado). Nenhuma versão recebe aprovação
automática. Interface ainda não homologada em navegador real.

### Prévia de geometria fundamental

A API autenticada POST /api/v1/foundation-preview rasteriza os programas
do kernel foundation em PNG RGBA transparente (32–1024 px). Aceita
preenchimento e traço RGBA, largura em pixels e supersampling explícito.
GET capabilities anuncia foundation_preview separadamente da operação
matemática. Veja [GEOMETRY_AUTHORING.md](GEOMETRY_AUTHORING.md) para o
contrato completo. A operação não escreve arquivos nem altera o corpus.
A interface visual de edição e composição será integrada em etapa própria.

### Composição de formas em camadas

POST /api/v1/foundation-composition-preview aceita A7_FOUNDATION_COMPOSITION_V1,
anunciado em foundation_composition. Combina programas válidos do lote
001 com estilo, offset, opacidade e visibilidade individuais, em ordem
explícita de trás para frente. Suaviza somente após compor as camadas.
Retorna PNG RGBA, receita, hashes e limites alfa; sem escrita persistente.
Veja [GEOMETRY_AUTHORING.md](GEOMETRY_AUTHORING.md) para campos e limites.
Controles de criação, reordenação e edição visual no navegador serão
integrados em 1C.2. Sem homologação, deploy ou treinamento.

#### Editor de camadas

Após conectar, use Estúdio de geometria — camadas: selecione família e
preencha parâmetros numéricos, adicione ou substitua uma camada, selecione
a peça, aplique propriedades de estilo/posição e organize a ordem.
Renderizar composição envia a receita aplicada ao servidor; os campos de
rascunho não entram automaticamente na prévia. Importe JSON de composição
com validação prévia no servidor ou exporte PNG/receita da prévia atual.
Sem alterações no dataset e sem gravação automática. A geometria permanece
limitada ao contrato de fundamentos; edição por arraste ainda não existe.

#### Transformações de camada (API)

O kernel layer_transform calcula matrizes afins pelas fórmulas existentes.
O compositor aceita transform opcional em cada camada, sem mudar sua
receita de geometria. Consulte [GEOMETRY_AUTHORING.md](GEOMETRY_AUTHORING.md).
A interface anterior permanece compatível; controles de transformação
serão adicionados em 2B. Sem execução de CI.

#### Controles de transformação no estúdio

Selecione uma camada, escolha a operação e informe seus parâmetros no
fieldset Transformações geométricas. Aplicar transforma matematicamente
a camada após a matriz atual; Restaurar matriz original limpa apenas a
matriz. O programa, pintura e deslocamento permanecem intactos. A matriz
e determinante ficam visíveis. Renderize novamente para obter PNG/JSON
atualizados. O painel usa exclusivamente o kernel autenticado existente,
sem IA; controles desativados se as capacidades forem incompatíveis.

#### Regiões booleanas (3A)

Uma camada rectangle pode conter region com operation (union,
intersection, difference, xor) e b_rect_grid [x,y,X,Y] de 0 a 1000.
O retângulo original deve estar alinhado à mesma grade. O resultado
exato é renderizado com contornos externos e de cavidades, sem linhas
internas da partição. Importação/exportação JSON mantém a operação.
Controles próprios no editor serão integrados em 3B.

#### Editor de recortes retangulares (3B)

Selecione uma camada retangular, escolha a operação e informe os
limites de B na grade 0..1000. Validar e aplicar região consulta o
kernel exato e mostra área e quantidade de células. Remover região
recupera A sem alterar as propriedades da camada. A precisa estar
alinhada à grade, e a operação precede a matriz e o deslocamento.
Renderize novamente para obter o PNG e a receita atualizados.

#### Booleanas de formas fechadas (3C.1)

Importe uma composição com shape_boolean opcional em camada fechada,
contendo operation e operand (family e program). União, interseção,
diferença e XOR usam cobertura geométrica na grade supersampled antes
da pintura. Não é resultado vetorial exato. O método retangular region
continua disponível separadamente. Controles visuais do operando B
serão adicionados em 3C.2; por enquanto edite a receita JSON.

#### Editor de booleanas fechadas (3C.2)

Selecione uma camada fechada sem região retangular, escolha a operação
e construa B com os parâmetros da família desejada. Em uma camada já
editada, Reutilizar B aplicado permite trocar a operação sem modificar B.
Valide e aplique; renderize para avaliar a cobertura e exportar PNG/JSON.
Remover booleana recupera A. O resultado permanece aproximado pela grade.

#### Extrusão de fundamentos (4A.1)

O kernel foundation_extrusion converte uma forma fechada simples em
polygonSolid nativo com profundidade centrada, transformações aplicadas,
cor RGB e câmera explícitas. A receita volumétrica é validada pelo motor
existente, com métricas de seção e malha. Não aceita regiões com cavidades
ou booleanas; não renderiza nesta etapa. Consulte GEOMETRY_AUTHORING.md
para o contrato; projeções e controles gráficos seguem em 4A.2.

#### Prévia volumétrica (4A.2)

Selecione forma fechada simples no estúdio, ajuste profundidade, cor,
segmentos de curva e câmera. Renderizar quatro direções usa o motor
nativo; o atlas 2x2 e a receita A7_VOLUMETRIC_V1 podem ser baixados,
bem como o pedido de prévia. Aviso de enquadramento não corrige a
câmera automaticamente. Não altera a composição 2D nem extruda recortes.

#### Extrusão de regiões retangulares (4B.1)

Na API de extrusão, inclua region da camada retangular no source.
O motor cria regionPrism com cavidades reais e paredes compartilhadas
sem faces internas. A prévia existente em quatro direções aceita essa
fonte. O controle de extrusão no editor permanece restrito a formas
simples até 4B.2. Rigs e booleanas curvas não são suportados.

#### Recortes volumétricos no editor (4B.2)

Aplique uma região retangular exata e use Renderizar quatro direções
na mesma camada. Ajuste profundidade, câmera e cor; o servidor cria
regionPrism com paredes externas e internas. O atlas e a receita
volumétrica são exportáveis; o pedido de prévia mantém a operação.
Em servidores anteriores a opção para regiões fica desativada.
Cavidades curvas e múltiplas peças continuam pendentes.

#### Extrusão de booleanas fechadas (4B.3)

A API de extrusão aceita shape_boolean e mesh_resolution (16/32/64/128),
com curve_segments null e sem region. O sólido booleanPrism tem cavidades
atravessantes e seção aproximada por células, não curvas vetoriais exatas.
A prévia em quatro direções usa a malha nativa. Resultados vazios e
contatos por vértice são rejeitados; ajuste a geometria ou resolução.
O editor ainda não oferece esses controles até 4B.4.

#### Extrusão de cavidades curvas no editor (4B.4)

Aplique uma booleana de formas fechadas, selecione a grade da malha
e renderize quatro direções. A grade controla a aproximação da seção,
não a resolução do PNG. O pedido e a receita preservam os operandos;
o resultado pode apresentar degraus. Se vazio ou não-manifold,
o servidor rejeita a extrusão. Sem ajuste automático ou promoção.

#### Montagem volumétrica (4C.1)

A API foundation-assembly-preview compõe 1..256 extrusões independentes
com câmera única, cor, espessura e centro de profundidade por peça.
O atlas RGBA 2x2 usa o mesmo z-buffer para todas. O recibo preserva
a receita nativa e informa contagens e soma de volumes, não união
volumétrica. Consulte GEOMETRY_AUTHORING.md. Controles no editor
serão adicionados em 4C.2.

#### Editor de montagem (4C.2)

Selecione uma camada fechada, ajuste a extrusão e adicione uma cópia.
Repita para outras peças. Edite e aplique centro Y, espessura, ID e cor.
Renderize com câmera única e baixe o atlas, receita ou pedido JSON.
A montagem é independente da composição 2D e fica em memória.

#### Salvar e recuperar montagem (4C.3)

Em Salvar e recuperar montagem, salve uma cópia local explícita ou baixe
o rascunho JSON. Para retomar, recupere a cópia do navegador ou carregue
o arquivo/pedido e valide. A substituição exige renderização válida;
falhas de validação conservam o trabalho aberto. O arquivo reproduzível
da prévia também pode ser importado. Não importa receita nativa isolada.
A cópia local não sincroniza entre dispositivos e não contém o token.

#### Aparência da montagem (4D.1)

A API aceita lighting na cena e material_profile em cada peça.
Reutiliza os parâmetros do motor nativo, incluindo sombras projetadas
e texturas procedurais. A malha não muda. Os controles visuais serão
integrados em 4D.2; o importador atual não substitui montagens com
esses campos para evitar perda de configurações.

#### Iluminação e materiais no editor (4D.2)

Na montagem, abra Material e acabamento da peça ou Iluminação e sombras
da cena. Marque a opção explícita, ajuste os campos e aplique.
Campos vazios mantêm o padrão; desmarcar e aplicar remove a configuração.
Sombras aumentam o custo de CPU. Os rascunhos e pedidos preservam a
aparência, e a importação valida a montagem antes de substituir.

#### Comparar acabamento (4D.3)

Use Comparar acabamento com padrão depois de aplicar materiais e luz.
Os dois atlas usam a mesma malha e câmera; o padrão omite apenas
a aparência explícita. O relatório verifica alpha idêntico e diferenças
RGB nos pixels totalmente opacos, por direção. Exporte o relatório
JSON para reproduzir a comparação; não é aprovação artística.

#### Presets de iluminação e material (4D.4)

Escolha um preset e clique Aplicar. A configuração expande os parâmetros
nos controles existentes; ajuste e aplique manualmente se desejar.
Renderize ou compare com o padrão quando pronto. Os rascunhos salvam
valores explícitos, não IDs de preset. Nenhuma alteração de cor base ou
geometria. Catálogo incompatível desabilita apenas os presets.

#### Biblioteca pessoal de acabamentos (4D.5)

Aplique a aparência da cena ou peça e salve-a com um nome na biblioteca.
Selecione o tipo, escolha um acabamento e aplique em outra montagem.
A biblioteca local não guarda a cor base ou a geometria. Exporte JSON
para outro dispositivo; a importação valida e substitui a biblioteca
somente com confirmação. Excluir não altera montagens que já usam os
valores expandidos. Não sincroniza com a VPS.

#### Chanfro de extrusão (4E.1)

A API aceita bevel opcional em extrusão simples convexa. A largura em
unidades de mundo deve ser positiva e menor que metade da espessura;
o motor rejeita também insets colapsados. Montagem preserva pedidos
importados com bevel e mostra a largura. O controle visual de criação
será integrado em 4E.2. Não suporta chanfro de regiões ou booleanas.

#### Ajustar chanfro (4E.2)

Na extrusão simples, informe a largura do chanfro e renderize.
Na montagem, escolha uma peça, altere a largura e clique Aplicar
propriedades; vazio remove o chanfro. O valor deve ser positivo
e menor que metade da espessura. O motor rejeita contornos não
convexos e insets que colapsam. Não se aplica a regiões/booleanas.
O pedido JSON conserva a largura. Nenhuma renderização automática.

#### Bordas arredondadas (4E.3)

A API aceita bevel_segments de 2 a 8 junto de bevel. O perfil
circular é aproximado por faces; os cantos do contorno continuam
mitrados e não há suavização de normais. Montagens importadas
preservam o número de segmentos. O seletor visual será integrado
em 4E.4. O chanfro anterior continua sendo o padrão sem segmentos.

#### Perfil de borda no Flask (4E.4)

Informe a largura do chanfro e escolha Reto (45°) ou Arredondado,
com 2 a 8 segmentos. O painel indica o limite conservador de
triângulos por peça. Na montagem, aplique as propriedades para
confirmar. Vazio remove a largura e os segmentos, e o modo reto
remove somente os segmentos. Renderize para avaliar o resultado.
A subdivisão melhora a aproximação do perfil, não suaviza normais
nem arredonda os cantos do contorno. Não há render automático.

#### Suavização de normais (4E.5)

No perfil arredondado, marque Suavizar iluminação da borda curva e
renderize. Na montagem, aplique as propriedades primeiro. A opção
não altera a malha, apenas o sombreamento das transições curvas.
Cantos mitrados e tampas planas permanecem definidos. A escolha
é salva no JSON; desmarcar ou voltar ao perfil reto remove a opção.
O custo por pixel pode aumentar; revisão visual necessária.

#### Microrrelevo de material (4E.6)

No perfil explícito de material, escolha Sulcos ou Martelado e preencha
intensidade (0..0,5) e frequência (0,1..100). Aplique e renderize.
Para desativar, use intensidade zero ou esvazie os três campos.
O relevo é apenas visual: a silhueta e a malha permanecem iguais.
Os valores ficam no rascunho JSON e podem ser salvos na biblioteca
de acabamentos. Servidores antigos não oferecem os novos campos.
