# A7 Drawing Lab — protótipo V1

Área isolada em /drawing-lab do painel Flask. O painel original continua na raiz. JavaScript nativo, Canvas 2D, Pillow CPU, sem Node, CDN ou novo serviço.

## Contrato
POST /api/v1/drawing-lab/preview, com o mesmo Bearer token do painel. Corpo: {"scene":{"schema":"A7_DRAWING_LAB_SCENE_V1","width":96,"height":96,"layers":[]}}.
Cada camada tem id único, kind, fill #RRGGBB, opacity 0..1, visible booleano e geometria:
- rect/ellipse: box [x,y,w,h] em pixels;
- polygon: points [[x,y],...];
- bezier: start [x,y], segments [[cx1,cy1,cx2,cy2,x,y],...], contorno fechado.
Ordem do fundo para frente. Coordenadas X direita, Y baixo. Limites locais do protótipo: 16–512 px, até 10.000 camadas, 64 pontos por polígono, 16 segmentos cúbicos por camada. Não são limites do treinador.

Resposta: cena, hash, PNG RGBA base64 com SHA-256, função TypeScript drawAsset(ctx), flags de revisão. O servidor e o TS usam a mesma aproximação poligonal; antialias e composição podem variar por renderizador. O Canvas de edição usa curvas nativas. Não alegar paridade pixel a pixel. O TS não depende de Paper.js nem de Phaser e pode ser usado com um contexto Canvas 2D.

O teto de 10.000 é por cena, não uma alocação antecipada ou uma meta obrigatória. O editor carrega o limite do servidor, mostra a contagem e mantém até 64 snapshots locais de desfazer/refazer por pilha, reduzindo essa quantidade quando o JSON acumulado excede 16 Mi caracteres (preserva ao menos o último snapshot). Sessões persistentes e seu histórico SQLite não são truncados. Para cenas grandes, prefira operações incrementais de até 64 por revisão e observe o PNG antes de pedir a exportação TypeScript. POST de cena integral (preview ou sessions) admite até 32 MiB de JSON; os demais endpoints mantêm seus orçamentos. Cenas com milhares de formas extensas, gradientes e recortes podem exigir mais tempo e memória; limites de pontos, segmentos, tamanho e efeitos continuam independentes. Proxy/VPS pode ter limite próprio de corpo ou timeout.

A edição local continua volátil, com desfazer/refazer e exportação JSON explícita. A API de preview continua stateless. Sessões compartilhadas são opcionais e persistentes, conforme abaixo. Integração MCP, exportação de histórico para corpus, máscaras e Paper.js permanecem pendentes. Não aprova arte, não cria datasets, não inicia treino, não modifica VPS.

## Validação
python -m unittest tests.test_drawing_lab (ou discover -s tests -p test_drawing_lab.py).
Revisar no navegador: adicionar/ocultar/reordenar camada, editar receita, desfazer/refazer, autenticar API, exportar TS e PNG. Validar equivalência visual antes de integrar ao Terrania. 

## Sessões compartilhadas (etapa 2)

- GET /api/v1/drawing-lab/sessions/{id}: consulta o snapshot atual; 404 se inexistente, sem criar banco.
- POST /api/v1/drawing-lab/sessions: corpo {"id":"slime-001","expected_revision":0,"scene":{...}}. Revisão zero cria; atualização exige a revisão atual. Conflito retorna HTTP 409 e current_revision. Resposta A7_DRAWING_SESSION_V1 com id, revision, scene e flags de não aprovação.
- O navegador consulta a cada 1,5 s enquanto visível, aceita alterações remotas apenas se não houver edição local pendente; conexão inicial exige carregar explicitamente uma sessão existente. Publicação sempre explícita. Desconectar não apaga o desenho local. O carregamento remoto confirmado substitui o histórico local. Exporte JSON antes de descartar trabalho.
- SQLite separado em drawing-lab.sqlite3 sob a raiz configurada, criado somente em escrita explícita. Transação BEGIN IMMEDIATE evita sobrescritas concorrentes. Guarda o último snapshot e, desde a etapa 3, um diário de alterações. Não constitui corpus de treinamento. Mesmo Bearer token existente, escopo compartilhado entre operadores autorizados; não há ACL por sessão. Não expor publicamente nem usar como canal de execução arbitrária.
- Para agente autorizado: consultar, editar cena, publicar com expected_revision e repetir; renderizar pela API de preview quando necessário. O navegador acompanha a cena, não o PNG CPU automaticamente. O MCP ainda não foi conectado.

## Caderno de trabalho para agentes (etapa 3)

Com o Bearer token existente, listar GET /api/v1/drawing-lab/sessions e criar uma cena vazia com POST /api/v1/drawing-lab/sessions. Para retomar sem ler o TypeScript:

- GET /api/v1/drawing-lab/sessions/{id}/summary: revisão, dimensões, IDs das camadas em ordem, aparência básica e última nota de retomada. Sem geometria integral. A nota informa sua revisão e se ainda corresponde à revisão atual.
- GET /api/v1/drawing-lab/sessions/{id}/layers/{layer_id}: geometria somente da camada escolhida.
- GET /api/v1/drawing-lab/sessions/{id}/observe: PNG CPU, hash e revisão; sem código nem receita completa. A interpretação visual requer cliente multimodal.
- POST /api/v1/drawing-lab/operations: {"id":"orc-001","expected_revision":1,"operations":[{"op":"update","id":"cape","changes":{"fill":"#884433"}}],"note":"Capa ajustada; próximo: mãos"}. Operações add (layer completo), update (id, changes), remove (id), move (id,index, zero-based). Identidade e tipo de camada não mudam por update. Lista vazia com nota não vazia permite checkpoint textual. Validação por operação; lote inteiro atômico e protegido por revisão. Retorna recibo compacto, não código.
- GET /api/v1/drawing-lab/sessions/{id}/steps: últimas 20 revisões registradas, operações, notas e hashes; revisões antigas anteriores à etapa 3 não são retroativamente registradas. Substituição integral é registrada como replace_scene. Desde a etapa 4, cada versão disponível possui snapshot íntegro; o diário não é necessário para reconstruir a cena.

A sessão não depende da memória do agente nem do navegador. O disco da VPS precisa montar a raiz do painel em volume persistente. Nenhum deploy foi executado; MCP ainda pendente. Não publicar automaticamente no jogo ou treino.

## Versões recuperáveis (etapa 4)

Cada escrita guarda a cena integral imutável com SHA-256, na mesma transação SQLite do snapshot atual e do diário. Nenhuma revisão é apagada por restauração. Instalações anteriores preservam a revisão atual na primeira escrita; versões antigas que só possuíam hashes não podem ser reconstruídas e não aparecem na lista.

- GET /api/v1/drawing-lab/sessions/{id}/versions: últimas 50 versões recuperáveis, hashes, notas e revisão atual, sem geometria. next_before permite a próxima página em /versions/before/{next_before}.
- GET /api/v1/drawing-lab/sessions/{id}/versions/{revision}: cena histórica validada, revisão e hash. 404 para revisão indisponível.
- POST /api/v1/drawing-lab/restore: {"id":"orc-001","expected_revision":7,"source_revision":3,"note":"Voltei à capa original; próximo: mãos"}. Cria revisão 8 com a cena da 3, sem alterar as demais. Nota explícita, validação de integridade e controle concorrente; 409 para revisão atual divergente.

O snapshot é JSON, não PNG nem TypeScript duplicado. Não há expurgo automático; acompanhar espaço em disco e incluir o banco em backup consistente SQLite. Não implica aprovação artística nem exportação para treino. Interface de seleção de versões e homologação na VPS ainda pendentes.

## Estilo de camada (etapa 5)
Campos opcionais e retrocompatíveis: gradient {"start":[0,0],"end":[0,96],"stops":[{"offset":0,"color":"#ffee99"},{"offset":1,"color":"#553322"}]} e stroke {"color":"#222222","width":1.5}. Coordenadas do gradiente em pixels da cena; 2–16 paradas crescentes, extremos 0 e 1. Contorno centrado com junções arredondadas, largura entre 1/3 e 64 px. null desativa o efeito. A operação update pode incluir esses campos mesmo quando ausentes anteriormente. O resumo indica presença de cada efeito; a geometria continua consultável individualmente. Renderização CPU recorta gradientes à forma; exportação TypeScript usa CanvasGradient e stroke. Sem promessa de igualdade raster entre Pillow e Canvas. Gradiente permite iluminação pintada, não simulação física ou sombra projetada. Campos antigos continuam válidos. Edição pelo JSON e pela API; controles visuais específicos, máscaras e transformações ainda pendentes.

## Workers persistentes e extrusão 2.5D (etapa 6)

Fila SQLite separada drawing-jobs.sqlite3. API autenticada POST /api/v1/drawing-lab/jobs com id único, kind e payload; GET /jobs (últimos 50), /jobs/{id} (status compacto), /jobs/{id}/result (resultado). Os caminhos são relativos a /api/v1/drawing-lab. Reenvio do mesmo ID e payload não duplica execução; ID com payload divergente é rejeitado. Tipos fechados (incluindo a extensão organic_tube da etapa 7): apply_operations (mesmo corpo da API de operações), render_preview (id da sessão, revision explícita), extrude_layer (id, expected_revision, layer_id, offset [dx,dy], light [lx,ly], prefix, note). Exemplo:

```json
{"id":"armor-volume-001","kind":"extrude_layer","payload":{"id":"orc-001","expected_revision":3,"layer_id":"armor","offset":[6,8],"light":[-1,-1],"prefix":"armor_side","note":"Volume da armadura; revisar"}}
```

Extrusão paralela 2.5D de retângulos ou polígonos estritamente convexos opacos (até 32 vértices); cria faces laterais visíveis atrás da face frontal, com cor calculada pela normal planar e luz. Preserva a face original e gera camadas comuns editáveis, exportáveis em TS e PNG. Não é render 3D, nem volume orgânico, nem sombra projetada. IDs de faces únicos e limite existente de camadas continuam válidos. O worker não interpreta texto livre nem inventa geometria de personagens; precisa de operações/forma base válidas.

Executar na VPS Linux em processo separado do Flask: python -m a7_dataset.drawing_worker --root /caminho/persistente (mesma raiz do painel); --once para smoke. Um supervisor por raiz, lock flock; se o cliente desconectar, não cancela a fila. Após reinício do supervisor, jobs running retornam a queued; recibo idempotente gravado na mesma transação do desenho evita repetir mutação já efetivada. Render usa versão imutável; resultado JSON fica no SQLite da fila. Não há pool paralelo, heartbeat, cancelamento, retry de falhas ou implantação automática. Configurar supervisor externo/restart e volume persistente antes de uso na VPS. Não usar NFS sem validar locks. Monitorar tamanho do banco e backups. Não há promoção, treino, shell livre ou chamada a modelo.


## Volumetria orgânica por tubos (etapa 7)

Novo job tipado organic_tube. Cria uma camada Bézier nomeada a partir de um eixo, dois raios e iluminação. Exemplo para antebraço:

```json
{"id":"forearm-001","kind":"organic_tube","payload":{"id":"orc-001","expected_revision":4,"recipe":{"schema":"A7_ORGANIC_TUBE_V1","layer_id":"forearm_right","start":[56,28],"end":[70,59],"radii":[9,6],"fill":"#87a55a","light":[-1,-1,2],"ambient":0.35},"note":"Antebraço direito; próximo: mão"}}
```

O worker calcula seis curvas cúbicas: dois lados com afunilamento suave e quatro arcos de extremidades arredondadas. A largura varia ao longo do eixo; o gradiente tem 13 pontos calculados a partir da normal circular e de luz XYZ normalizada (X direita, Y baixo, Z para a câmera). O gradiente é transversal e usa o maior raio; a iluminação em partes estreitas e extremidades é uma aproximação, não um campo de altura real, normal map, sombra projetada ou solução anatômica. Sem nova dependência. A camada resultante é editável no editor existente e exportável em TypeScript e PNG. A receita original permanece no payload persistente do job, e o diário registra as operações expandidas. Não há reparametrização automática da camada existente neste estágio.

Validação: raios 1–128 px; eixo entre o maior raio e 1024 px; luz não nula com Z não negativo; ambiente 0–1; limites do Drawing Lab e IDs únicos. O operador precisa fornecer a geometria base, não interpreta texto livre. Job usa revisão fixa, transação e recibo idempotente já existentes. Para ajustar o resultado, use as operações de edição ou uma nova revisão. Não iniciar treino ou publicar no jogo. Testes e homologação visual pendentes.

## Cadeias articuladas (etapa 8)
Novo job articulated_chain com payload id, expected_revision, recipe e note. Receita A7_ARTICULATED_CHAIN_V1: prefix, joints (3–9 centros [x,y]), radii (um por centro), fill, light XYZ e ambient. Cada par adjacente gera um tubo Bézier nomeado prefix_segment_N, com o mesmo centro e raio no encaixe. Exemplo: joints [[25,25],[45,48],[62,35]], radii [9,7,5]. A cadeia é validada integralmente e publicada em uma transação, com recibo idempotente. Partes posteriores sobrepõem anteriores. Não é rig, IK, união booleana ou garantia de iluminação contínua nas junções; edições independentes não mantêm automaticamente os encaixes. Próximo passo: agrupamento e reparametrização da cadeia.

## Efeitos reservados
GET /api/v1/drawing-lab/effects/catalog (mesma autenticação) expõe A7_DRAWING_EFFECT_CATALOG_V1. Todas as famílias são planned/executable=false, e não existem jobs de efeitos aceitos. Ver [DRAWING_EFFECTS_ROADMAP.md](DRAWING_EFFECTS_ROADMAP.md). Não anunciar efeitos como disponíveis até implementação, testes e revisão visual.


## Grupos e transformação conjunta (etapa 9)

Campo opcional group (ID de 1–48 caracteres, null remove) em cada camada, incluindo no resumo compacto. Atribuição via update/changes; cadeias articulated_chain novas recebem o prefixo como grupo. Camadas antigas continuam válidas e podem ser agrupadas explicitamente. Grupos planos, sem hierarquia ou rig; pertencimento não altera a ordem de pintura.

Operação transform, direta ou pelo job apply_operations:

```json
{"op":"transform","target":{"group":"arm"},"pivot":[40,40],"translation":[5,0],"rotation_deg":30,"scale":1.2}
```

Alternativa target {"ids":["cape","cape_trim"]}. Seleção deve existir e não conter IDs duplicados. Transformação de similaridade: rotação em graus no sentido horário visual (Y baixo), escala uniforme positiva 0,05–20 e deslocamento após rotação/escala em torno do pivô. Gradiente acompanha a geometria e largura do contorno escala junto. Retângulo rotacionado vira polígono, elipse rotacionada vira Bézier cúbica aproximada; IDs, grupos, pintura e ordem são preservados. Transformação grava geometria final, sem matriz acumulada. Não é deformação esquelética, escala não uniforme ou relighting. Limites existentes de coordenadas, contornos e cenas são validados antes de aceitar; nenhuma alteração parcial. Revisões anteriores recuperáveis. Edição JSON/API, sem controles gráficos de grupo nesta etapa. Efeitos permanecem reservados.

## Máscaras geométricas e recortes (etapa 10)

Campo opcional clips (lista de até quatro referências {id,mode}, null ou [] desativa). Modos intersect (mantém interior) e subtract (retira interior), aplicados sequencialmente ao preenchimento e contorno da camada alvo. A geometria da fonte é usada mesmo oculta; cor, opacidade, recortes próprios e ordem da fonte não entram no cálculo. Não é grafo recursivo: referências a outras máscaras não são avaliadas, e autorreferência ou ID inexistente são rejeitados. A fonte pode ser retângulo, elipse, polígono ou Bézier. Usar contornos simples sem auto-interseção para reduzir divergências raster. Exemplo de edição direta ou via job apply_operations:

```json
{"op":"update","id":"cape_pattern","changes":{"clips":[{"id":"cape_shape","mode":"intersect"},{"id":"cape_hole","mode":"subtract"}]}}
```

Criar primeiro as fontes; para remover uma fonte, retirar antes todas as referências. Mover um grupo que contenha alvo e fonte mantém o encaixe; mover apenas um deles altera deliberadamente a relação de recorte. O resumo expõe IDs/modos sem geometria. Pillow compõe máscara binária em supersampling; Canvas e TS usam clip evenodd com save/restore por camada. Não apaga camadas inferiores, não altera a geometria, não é booleano vetorial nem máscara de alpha variável. Diferenças de antialias/curvas entre renderizadores permanecem possíveis. Sem controles gráficos específicos nesta etapa. Efeitos dinâmicos continuam reservados; testes e homologação pendentes.

## Gradientes radiais e alpha variável (etapa 11)

O campo gradient aceita também a forma concêntrica {"center":[48,48],"radius":24,"stops":[{"offset":0,"color":"#aaddff","alpha":1},{"offset":1,"color":"#3377dd","alpha":0}]}. Raio 0,001–1024 px, centro em coordenadas de cena; fora do raio vale a última parada. Cada parada dos dois tipos (linear ou radial) aceita alpha opcional entre 0 e 1, padrão 1. A opacidade da camada multiplica o alpha de preenchimento. Contorno conserva sua opacidade original; recortes geométricos continuam aplicáveis. CPU interpola canais RGB e alpha separadamente e compõe com Pillow; Canvas usa gradiente nativo RGBA. Diferenças de interpolação, rasterização e antialias devem ser avaliadas, não se promete paridade pixel a pixel. Gradientes radiais acompanham centro e raio em transformações de grupo. O resumo indica tipo e presença de alpha variável. Compatível com cenas anteriores; não introduz dependências. Edição por JSON/API e workers existentes; não é máscara alpha independente, iluminação física, blur ou emissão real. Famílias de efeitos permanecem planejadas, sem jobs novos habilitados.

## Sombras projetadas e reflexos pintados (etapa 12)

Dois jobs tipados, com payload id, expected_revision, recipe e note. projected_shadow aceita receita A7_PROJECTED_SHADOW_V1: source, layer_id, color, opacity (0 < opacity <= 1), offset [dx,dy] de 0,5 a 128 px e receiver (ID de camada visível abaixo da fonte, ou null). Copia apenas a silhueta original, desloca e insere abaixo da fonte; receiver recorta a sombra à sua geometria. Não reproduz contornos, não aceita fonte com recortes ou alpha de preenchimento variável, nem receptor recortado. Sombra rígida estilizada, não ray tracing, mapa de profundidade ou penumbra. A fonte original não é alterada.

specular_spot aceita receita A7_SPECULAR_SPOT_V1: source, layer_id, color, opacity, center [x,y] e radius (1–128 px). Insere uma elipse com gradiente radial de alpha, recortada pela geometria da fonte e seus recortes (até três na fonte), imediatamente acima dela. Fonte com preenchimento opaco; não calcula reflexão física nem iluminação de outras superfícies. Camadas geradas herdam grupo da fonte quando houver; são independentes, sem recalcular automaticamente após mudanças na fonte. Limites de cena e IDs únicos continuam válidos.

Exemplo de job:
```json
{"id":"armor-shine-001","kind":"specular_spot","payload":{"id":"orc-001","expected_revision":5,"recipe":{"schema":"A7_SPECULAR_SPOT_V1","source":"armor","layer_id":"armor_glint","color":"#fff0d0","opacity":0.65,"center":[42,38],"radius":9},"note":"Revisar brilho da armadura"}}
```

Os jobs produzem operações comuns add/move, transacionais e idempotentes, com histórico e exportação PNG/TS existentes. Não ativam famílias de efeitos dinâmicos nem dependem de GPU. Homologação e paridade visual entre renderizadores pendentes.


## Materiais vetoriais procedurais (etapa 13)

Job material_pass, payload id, expected_revision, recipe e note. Receita A7_DRAWING_MATERIAL_V1: source (camada com preenchimento opaco e visível), prefix (ID até 45 caracteres), family (wood, stone, metal, leather, fabric, organic), seed (uint32), count (2–24 detalhes) e strength (0 < strength <= 1). A seed determina posições e tonalidades; a cor base vem do fill da fonte. O worker gera polígonos comuns recortados à fonte e aos seus recortes geométricos (máximo três recortes próprios), imediatamente acima da fonte, sem alterar sua geometria ou preenchimento. Herda grupo quando presente. Mantém as camadas superiores originais. Detalhes têm IDs prefix_00 etc., editáveis individualmente; colisões ou orçamento superior a 10.000 camadas rejeitam o job. Limite de 48 operações por passagem.

| Família | Forma dos detalhes |
|---|---|
| wood | veios ondulados longitudinais |
| stone | pequenas facetas irregulares |
| metal | marcas estreitas paralelas |
| leather | vincos finos e poros estilizados |
| fabric | faixas cruzadas de trama e urdidura |
| organic | manchas arredondadas |

Exemplo:

```json
{"id":"wood-001","kind":"material_pass","payload":{"id":"staff","expected_revision":3,"recipe":{"schema":"A7_DRAWING_MATERIAL_V1","source":"shaft","prefix":"wood_grain","family":"wood","seed":42,"count":12,"strength":0.6},"note":"Revisar veios"}}
```

Acabamento vetorial 2D, não material PBR, mapa normal, textura raster ou novo renderer. A direção inicial segue os eixos do bounding box visível; formas côncavas podem ocultar detalhes, e regiões menores que quatro pixels são recusadas. Sem orientação por curvatura, relevo físico, recomposição automática após edição da fonte ou garantia de qualidade visual. Combinar com iluminação existente; gerar material antes de brilhos caso se queira preservar sua ordem. Exporta pelas mesmas rotas PNG/TS, utiliza a fila e recibos idempotentes existentes e não ativa os efeitos reservados. Separado do motor volumétrico e do Graphics Core. Testes de determinismo, recorte, fila e regressão preparados; revisão artística, benchmark e homologação pendentes.


## Refinamento de materiais (etapa 14)

O mesmo job material_pass aceita A7_DRAWING_MATERIAL_V2, com todos os campos V1 e cinco novos campos obrigatórios: angle_deg (-360 a 360, sentido horário visual), detail_scale (0,25–2, escala em torno do centro de cada detalhe, não densidade), contrast (0–1, multiplicador da diferença de cor), relief (0–1, intensidade de luz/sombra pintada) e light ([x,y] em espaço de cena, não nulo). O frame rotacionado cobre o bounding box visível, e o recorte geométrico mantém os detalhes na silhueta. O relevo usa gradiente linear em cada detalhe, da região oposta à luz à região iluminada, sem novas camadas. A fonte e demais camadas não são alteradas. Com angle_deg=0, detail_scale=1, contrast=1, relief=0, a saída é idêntica à V1; receitas e jobs V1 mantêm o algoritmo e a sequência de números aleatórios existentes. Limites de coordenadas, camadas e operações permanecem; transformações muito grandes podem ser recusadas integralmente.

Exemplo de receita dentro de material_pass:

```json
{"schema":"A7_DRAWING_MATERIAL_V2","source":"shaft","prefix":"grain","family":"wood","seed":42,"count":12,"strength":0.6,"angle_deg":30,"detail_scale":0.8,"contrast":0.9,"relief":0.5,"light":[-1,-1]}
```

É orientação planar global e relevo pintado, não mapeamento UV, deformação por curvatura, normal map, simulação de material ou sombras físicas. A cor de referência continua sendo fill da fonte, não amostra do gradiente subjacente; o resultado depende da composição e deve passar por revisão artística. Contagem de detalhes não aumenta com escala. Sem dependências, migrações ou alterações de efeitos reservados. Testes V1/V2, geometria, iluminação, recorte, exportação e worker preparados; homologação e benchmark pendentes.


## Materiais sobre eixos curvos (etapa 15)

A7_DRAWING_MATERIAL_V3 usa o mesmo job material_pass. Mantém os campos básicos V1 e os controles detail_scale, contrast, relief e light da V2, substituindo angle_deg por axis (três pontos de controle de Bézier quadrática) e radii (raios inicial/final em pixels). V1/V2 continuam com os mesmos caminhos de execução. A coordenada longitudinal segue o parâmetro da curva, não comprimento de arco; a transversal é projetada por seno na normal local, comprimindo detalhes nas bordas para sugerir uma seção circular. O raio varia suavemente. Polígonos são recortados ao domínio UV e subdivididos antes da projeção (até 64 vértices). A silhueta e os recortes originais da fonte ainda limitam o desenho. A iluminação de relevo continua sendo gradiente pintado em espaço de cena.

Exemplo de receita:

```json
{"schema":"A7_DRAWING_MATERIAL_V3","source":"arm","prefix":"skin","family":"organic","seed":42,"count":12,"strength":0.6,"axis":[[30,24],[55,40],[56,72]],"radii":[9,6],"detail_scale":1,"contrast":0.9,"relief":0.4,"light":[-1,-1]}
```

A origem e o fim do eixo devem ser distintos; distância entre eles de pelo menos o maior raio e no máximo 1024 px. Controle intermediário deve projetar entre 10% e 90% da corda; raio 1–128 px; curvatura máxima vezes raio deve ser menor que 0,8 para evitar dobras locais. A geometria de referência é fornecida explicitamente pela IA, não inferida da silhueta. Não é UV 3D, não cria a forma base, não cobre automaticamente as tampas, não garante cobertura integral nem ausência de interseções globais. Detalhes podem ser ocultados pelo recorte; não se recalcula após edição isolada da fonte. Não ativa efeitos reservados nem altera fila, limites de cena ou dependências. Testes de projeção, validação, render, persistência e compatibilidade adicionados; homologação visual pendente.


## Desgaste procedural (etapa 16)

Job wear_pass, receita A7_DRAWING_WEAR_V1. É uma etapa separada dos materiais V1–V3, sem mudar suas receitas. Quatro padrões: crack (fissuras angulares afuniladas), scratch (riscos finos), stain (manchas com alpha radial) e edge_wear (marcas claras ancoradas ao perímetro original, amostrado proporcionalmente ao comprimento). Todos usam geometria/gradientes existentes, sem imagem externa, determinísticos por seed. Campos: source, above (null para inserir imediatamente acima da fonte, ou ID de uma camada acima dela recortada à fonte), prefix (até 45 caracteres), pattern, seed uint32, count (1–24), strength (0 < valor <= 1), size (1–64 px) e angle_deg (-360–360, eixo médio das fissuras/riscos; não usado em manchas ou desgaste de borda). A cor deriva do fill da fonte, mais escura nas fissuras/manchas e mais clara nos riscos/bordas. A fonte deve ter preenchimento opaco visível e até três recortes; os detalhes copiam seus recortes e grupo. O âncora explícito permite inserir acima dos detalhes de material sem mover camadas não relacionadas.

```json
{"id":"wear-001","kind":"wear_pass","payload":{"id":"shield","expected_revision":5,"recipe":{"schema":"A7_DRAWING_WEAR_V1","source":"plate","above":"metal_11","prefix":"scratch","pattern":"scratch","seed":42,"count":8,"strength":0.6,"size":12,"angle_deg":-30},"note":"Revisar desgaste"}}
```

Não altera silhueta, não remove material real, não simula fratura, oxidação química ou desgaste 3D. Bordas internas de recortes não são amostradas; o perímetro da fonte pode estar fora da área visível. Marcas recortadas podem ficar parcialmente ou totalmente ocultas em formas côncavas. A orientação é planar; não segue automaticamente o eixo da V3. Limites de 10.000 camadas e 64 operações permanecem (até 48 operações por passagem). Exportação PNG/TS, histórico e idempotência existentes. Efeitos dinâmicos continuam reservados; testes e homologação pendentes.


## Gosma estática experimental (etapa 17)

Primeiro operador da frente de efeitos: job slime_static com payload id, expected_revision, recipe e note. Receita A7_DRAWING_SLIME_V1: layer_id, center [x,y], size [largura,altura] nominal 8–256 px, color #RRGGBB, seed uint32, lobes 2–6, viscosity, surface_tension e translucency (0–1), light [x,y] não nulo. O contorno usa uma função radial positiva e periódica amostrada em 64 pontos, com modulação angular sem sobreposição de bolhas, amplitude reduzida por surface_tension e abaulamento inferior reduzido por viscosity. A dimensão real pode exceder a nominal; os limites geométricos da cena ainda se aplicam. Gradiente radial deslocado em direção à luz com cinco paradas de cor/alpha; a opacidade máxima é 1 - 0,65 * translucency. Tudo em uma camada editável, compatível com o renderer existente, máscaras, PNG RGBA e TypeScript.

```json
{"id":"slime-001","kind":"slime_static","payload":{"id":"monster","expected_revision":1,"recipe":{"schema":"A7_DRAWING_SLIME_V1","layer_id":"slime_body","center":[48,48],"size":[55,39],"color":"#69b74d","seed":42,"lobes":4,"viscosity":0.65,"surface_tension":0.55,"translucency":0.4,"light":[-1,-1]},"note":"Revisar silhueta e alpha"}}
```

Os parâmetros são controles artísticos, não unidades físicas. Sem união metaball, simulação, refração, movimento, interação com gravidade real, escorrimento ou animação. Não é uma garantia de qualidade visual; o brilho é pintado, não físico. O catálogo passa a anunciar apenas slime como experimental_static com job_kind e schema; executable indica implementação no código, não disponibilidade na VPS. As outras sete famílias permanecem planned e não executáveis. As menções históricas de catálogo inteiramente reservado nas etapas anteriores descrevem aquelas versões. Sem alteração de dados de treinamento. Próxima etapa proposta: escorridos com ancoragem explícita e pescoço afunilado.


## Escorrimentos e gotas estáticos (etapa 18)

Job drip_static, payload id, expected_revision, recipe e note. Receita A7_DRAWING_DRIP_V1: layer_id, source (ID da camada de aderência ou null para gota independente), attachment [x,y] (início da forma), gravity [x,y] não nulo, length 6–192 px, width 2–48 px e <= 75% do comprimento, viscosity e translucency 0–1, color #RRGGBB e light [x,y] não nulo. Curva fechada de seis ou sete segmentos Bézier cúbicos, com pescoço de largura variável, bulbo e ponta arredondada. A viscosidade estilizada aumenta a largura do pescoço. Gradiente transversal com pico deslocado pela luz, alpha variável e opacidade 1 - 0,65 * translucency.

```json
{"id":"drip-001","kind":"drip_static","payload":{"id":"monster","expected_revision":2,"recipe":{"schema":"A7_DRAWING_DRIP_V1","layer_id":"slime_drip","source":"slime_body","attachment":[48,64],"gravity":[0,1],"length":25,"width":10,"viscosity":0.6,"translucency":0.4,"color":"#69b74d","light":[-1,-1]},"note":"Revisar contato e ponta"}}
```

Modo aderido: verifica ponto de contato dentro/sobre o contorno canônico e centro do bulbo fora dele. Fonte visível, com opacidade positiva e sem recortes próprios. Insere imediatamente acima da fonte e herda seu grupo; subtrai sua silhueta apenas da nova camada, evitando dupla composição alpha no interior. A máscara não apaga a fonte nem camadas inferiores. Modo independente: source=null, ponta inicial afunilada e sem referência ou recorte. Operações add/move atômicas, histórico e recibos existentes. Não há união booleana real, fusão óptica ou garantia de continuidade em fontes côncavas; antialias pode produzir costura. O contato é geométrico, não teste de alpha efetivo; mudanças isoladas da fonte não recalculam a gota. Sem simulação, desprendimento ao longo do tempo, refração ou animação. Catálogo anuncia slime e drip experimentais; seis outras famílias continuam reservadas. Testes escritos, homologação pendente.


## Água estática experimental (etapa 19)

Job water_static, payload id, expected_revision, recipe e note. Receita A7_DRAWING_WATER_V1: prefix (ID até 40 caracteres), center [x,y], size [dimensão longitudinal 12–384 px, transversal 8–256 px], flow [x,y] não nulo, color #RRGGBB, seed uint32, ripples (0–12), amplitude, reflection e translucency (0–1). O vetor flow define o eixo longitudinal da superfície, sem velocidade física. Corpo elíptico de 64 pontos com gradiente transversal de cor e alpha; as bordas transversais recebem alpha reduzido quando translucency > 0. Cada ondulação é uma faixa de 34 pontos com deslocamento senoidal transversal ao fluxo, espessura afunilada e transparência gradual nas extremidades. A seed controla fase e extensão, amplitude controla curvatura, reflection controla o brilho pintado. Os detalhes são recortados pelo corpo e não alteram sua geometria. Com ripples=0, gera apenas a superfície. Opacidade do corpo 1 - 0,65 * translucency; as faixas são sobrepostas por source-over, podendo aumentar localmente o alpha.

```json
{"id":"water-001","kind":"water_static","payload":{"id":"pond","expected_revision":1,"recipe":{"schema":"A7_DRAWING_WATER_V1","prefix":"pond","center":[48,48],"size":[70,40],"flow":[1,0],"color":"#3989b9","seed":42,"ripples":6,"amplitude":0.65,"reflection":0.7,"translucency":0.4},"note":"Revisar brilho e ondulações"}}
```

Até 13 camadas/13 operações por job, com grupo prefix e IDs prefix_body, prefix_wave_00 etc. A fonte precede suas referências de máscara. A receita é determinística; colisões de IDs, orçamento excedido ou coordenadas inválidas rejeitam o plano inteiro. Exporta pelos renderizadores já existentes, sem novas dependências, e conserva histórico e recibos. É uma poça/superfície elíptica estilizada, não água em contorno arbitrário, espuma, refração real, reflexo de objetos, dinâmica de fluidos ou animação. As bordas em torno da elipse inteira não têm fade radial uniforme; a suavização do contorno é a do renderizador. Catálogo anuncia slime, drip e water como experimentais estáticos; cinco famílias continuam reservadas. Testes preparados; revisão visual, benchmark e homologação pendentes. Não ativa produção, treinamento ou implantação.


## Fumaça estática experimental (etapa 20)

Job smoke_static, payload id, expected_revision, recipe e note. Receita A7_DRAWING_SMOKE_V1: prefix (ID até 40 caracteres), origin [x,y] (centro da primeira nuvem), drift [x,y] não nulo, length 8–256 px (distância entre centros inicial/final no eixo), radius 3–64 px (raio inicial), puffs 4–16, spread, density, turbulence, dissipation (0–1), color #RRGGBB e seed uint32. A distância entre centros no eixo deve ser <= raio inicial. Cada nuvem é uma elipse circular com gradiente radial de alpha que chega a zero no contorno. O raio cresce até radius * (1 + spread); a opacidade individual cai segundo density * 0,78 * (1 - dissipation * t)^1,5. Meandro lateral suave definido por seno com fase e frequência derivadas da seed, limitado a 0,85 * radius * turbulence * t. Camadas mais distantes desenhadas primeiro. O grupo prefix permite mover a pluma como unidade; IDs prefix_puff_00 etc.

```json
{"id":"smoke-001","kind":"smoke_static","payload":{"id":"campfire","expected_revision":1,"recipe":{"schema":"A7_DRAWING_SMOKE_V1","prefix":"smoke","origin":[48,80],"drift":[0,-1],"length":48,"radius":9,"spread":0.7,"density":0.65,"turbulence":0.5,"dissipation":0.8,"color":"#66717a","seed":42,"puffs":8},"note":"Revisar dissipação"}}
```

Até 16 camadas/16 operações; respeita limites de cena, IDs, histórico e recibos existentes. Com density=0 as camadas são invisíveis por opacidade; dissipation=1 zera a última nuvem. A composição source-over aumenta alpha nas sobreposições e não é integração de densidade física, nem garantia de continuidade visual em todos os parâmetros. A forma pode sair do canvas; não é recortada automaticamente ao enquadramento além do raster normal. Não há blur de pós-processamento, ruído volumétrico, simulação de vento, advecção ou animação. A seed controla o meandro, não altera a geometria quando turbulence=0. Exporta pelas rotas PNG RGBA e TypeScript existentes. Catálogo anuncia slime, drip, water e smoke experimentais estáticos; fogo e efeitos de combate continuam reservados. Sem dependências ou ativação de produção. Testes preparados; homologação visual e benchmark pendentes.


## Fogo estático experimental (etapa 21)

Job fire_static, payload id, expected_revision, recipe e note. Receita A7_DRAWING_FIRE_V1: prefix (ID até 40 caracteres), origin [x,y] (centro da base), rise [x,y] não nulo, size [largura 8–192 px, altura 12–256 px], fuel, temperature, turbulence (0–1), tongues (2–6), embers (0–8), seed uint32. O contorno é um gráfico superior com picos e vales ordenados e arco inferior arredondado; uma cisalha dependente da seed e turbulence inclina a chama, sem cruzamento da geometria por essa transformação. Fuel controla dimensões e opacidade; temperature interpola paletas artísticas de vermelho/laranja/amarelo a amarelo claro/branco. Núcleo menor recortado à silhueta, com gradiente de alpha; brasas opcionais acima do corpo, com fade radial e IDs próprios. Sem halo externo automático. Até 10 camadas/10 operações, grupo prefix; fuel=0 deixa todas as camadas invisíveis por opacidade.

```json
{"id":"fire-001","kind":"fire_static","payload":{"id":"campfire","expected_revision":1,"recipe":{"schema":"A7_DRAWING_FIRE_V1","prefix":"flame","origin":[48,76],"rise":[0,-1],"size":[36,48],"fuel":0.85,"temperature":0.75,"turbulence":0.65,"tongues":3,"embers":3,"seed":42},"note":"Revisar chama e núcleo"}}
```

Controle artístico estático, não temperatura em kelvin, combustão, emissive map, luz sobre outras camadas, advecção, partículas animadas ou simulação física. A composição source-over pode aumentar alpha no núcleo. As brasas são estáticas e separadas intencionalmente; a altura nominal não inclui brasas ou arco inferior. Não promete continuidade temporal nem qualidade artística aprovada. A geometria original permanece intacta; IDs duplicados ou orçamento de cena excedido rejeitam o job inteiro. Exportação PNG RGBA/TS, histórico e idempotência existentes. Catálogo anuncia cinco famílias naturais experimentais estáticas; rastro, projétil e orbe permanecem planejados. Testes escritos, homologação visual e benchmark pendentes. Sem novas dependências ou ativação de produção.


## Rastro de espada estático experimental (etapa 22)

Job sword_trail_static, payload id, expected_revision, recipe e note. Receita A7_DRAWING_SWORD_TRAIL_V1: prefix (ID até 40 caracteres), path {center:[x,y],radius:8–256 px,start_deg:-360–360,sweep_deg: magnitude 10–170 graus}, width [largura total da cauda, largura total da frente] (cada uma 0,5–64 px e <= radius), color #RRGGBB, opacity, fade e glow (0–1). Ângulos crescem no sentido horário visual (Y para baixo); sweep negativo inverte a direção. O arco usa 32 amostras por lado, com interpolação suave de largura, raio interno positivo e uma faixa poligonal fechada de 64 pontos. Fade=1 reduz a opacidade da cauda a zero no início do gradiente; a aproximação é linear na corda entre os extremos, não por comprimento de arco. Glow adiciona um núcleo estreito recortado à faixa; glow=0 gera apenas o corpo. Núcleo e corpo têm alpha independente e composição source-over, não aditiva. Não cria halo externo.

```json
{"id":"slash-001","kind":"sword_trail_static","payload":{"id":"knight","expected_revision":1,"recipe":{"schema":"A7_DRAWING_SWORD_TRAIL_V1","prefix":"slash","path":{"center":[48,48],"radius":28,"start_deg":-110,"sweep_deg":145},"width":[1,12],"color":"#79bdff","opacity":0.85,"fade":1,"glow":0.8},"note":"Revisar rastro de ataque"}}
```

Até duas camadas e duas operações add; grupo prefix, IDs prefix_body e prefix_core. Sem semente: geometria é completamente determinada pela receita. O centro é a referência artística do movimento, não uma articulação vinculada automaticamente. Os limites de coordenadas, IDs e camadas continuam válidos. A aproximação de gradiente pode deixar alpha diferente entre as bordas radiais nas extremidades. Não há curva arbitrária, animação, duração, hitbox, colisão, acoplamento ao esqueleto nem efeito emissivo sobre objetos vizinhos. Exportação PNG RGBA/TS, histórico e recibos existentes. Catálogo anuncia seis famílias experimentais estáticas; projétil e orbe ainda planejados. Sem novas dependências, deploy ou treinamento. Testes preparados; revisão visual e benchmark pendentes.


## Projéteis gráficos estáticos (etapa 23)

Job projectile_static, payload id, expected_revision, recipe e note. Receita A7_DRAWING_PROJECTILE_V1: prefix (ID até 40 caracteres), style (arrow ou energy), tip [x,y] (ponta do sprite), direction [x,y] não nulo, size [comprimento 6–192 px, largura 2–64 px e <= comprimento], color #RRGGBB, opacity e glow (0–1), trail_length (0–256 px), trail_width (0,5–64 px) e trail_opacity (0–1). O referencial é a ponta: o corpo se estende no sentido contrário ao vetor normalizado direction. Flecha é ícone de fantasia simplificado em uma silhueta única, não desenho técnico; energia usa contorno afunilado amostrado em 62 pontos. Rastro opcional de 34 pontos atrás do corpo, com fade linear e largura crescente; glow opcional acrescenta núcleo recortado ao corpo. Com trail_length=0 ou trail_opacity=0, não cria a camada de rastro. Com glow=0 não cria núcleo. Opacity=0 deixa todo o conjunto invisível. A receita não necessita de seed.

```json
{"id":"bolt-001","kind":"projectile_static","payload":{"id":"mage","expected_revision":1,"recipe":{"schema":"A7_DRAWING_PROJECTILE_V1","prefix":"bolt","style":"energy","tip":[72,48],"direction":[1,0],"size":[24,12],"color":"#78a6ff","opacity":0.9,"glow":0.8,"trail_length":28,"trail_width":7,"trail_opacity":0.7},"note":"Revisar sprite e rastro"}}
```

Até três camadas e três operações add, grupo prefix, IDs prefix_trail, prefix_body, prefix_core. As camadas são editáveis e exportáveis por PNG RGBA/TypeScript. Os limites de coordenadas, orçamento de camadas e unicidade de IDs são validados antes da aplicação atômica. O rastro termina no extremo traseiro nominal do corpo; formas estreitas podem apresentar uma costura ou separação visual. Não é movimento, velocidade, duração, balística, hitbox, colisão, sistema de dano, iluminação física ou animação. A âncora tip é metadado da receita original do job, não um novo campo no schema de cena. Catálogo anuncia sete famílias experimentais estáticas; orbe permanece reservado. Sem novas dependências, deploy ou treinamento. Testes preparados, homologação visual e benchmark pendentes.


## Orbes mágicos estáticos (etapa 24)

Job orb_static, payload id, expected_revision, recipe e note. Receita A7_DRAWING_ORB_V1: prefix (ID até 40 caracteres), center [x,y], radius (3–128 px), color #RRGGBB, opacity, core, glow (0–1), filaments (0–6), seed uint32 e light [x,y] não nulo. Corpo circular com gradiente radial deslocado na direção de luz para sugerir volume. Núcleo menor com alpha radial e recorte à silhueta; core=0 o omite. Glow controla halo opcional desenhado atrás, com raio máximo de 1,5 vezes o raio do corpo e opacidade máxima de 0,38 vezes a opacidade da receita. Glow=0 omite o halo. Filamentos são arcos estreitos, com extremidades afuniladas, posições determinadas pela seed e recorte ao corpo. A seed afeta apenas os filamentos. Opacity=0 deixa todo o conjunto invisível.

```json
{"id":"orb-001","kind":"orb_static","payload":{"id":"mage","expected_revision":1,"recipe":{"schema":"A7_DRAWING_ORB_V1","prefix":"mana","center":[48,48],"radius":20,"color":"#5685f0","opacity":0.9,"core":0.8,"glow":0.4,"filaments":3,"seed":42,"light":[-1,-1]},"note":"Revisar núcleo e volume"}}
```

Até nove camadas/nove operações add. Grupo prefix, IDs prefix_halo, prefix_body, prefix_core e prefix_arc_00 etc. Halo é estilizado, não emissive map, bloom, shader, ou luz física sobre outras camadas. Alpha composto por source-over, não aditivo. Sem pulso, movimento de partículas, animação ou lógica de combate. Geometria editável e exportação PNG RGBA/TS pelos caminhos existentes. Validação integral antes da edição; limites, histórico e recibos permanecem. Catálogo registra as oito famílias como experimental_static, review_required=true, animation_available=false. Não equivale à aprovação dos efeitos. Próxima frente: auditoria da implementação e das receitas, renderizações reais, revisão artística e benchmark, antes de um contrato temporal separado. Sem dependências ou ativação de produção. Testes preparados; execução e homologação pendentes.
