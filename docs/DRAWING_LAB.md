# A7 Drawing Lab — protótipo V1

Área isolada em /drawing-lab do painel Flask. O painel original continua na raiz. JavaScript nativo, Canvas 2D, Pillow CPU, sem Node, CDN ou novo serviço.

## Contrato
POST /api/v1/drawing-lab/preview, com o mesmo Bearer token do painel. Corpo: {"scene":{"schema":"A7_DRAWING_LAB_SCENE_V1","width":96,"height":96,"layers":[]}}.
Cada camada tem id único, kind, fill #RRGGBB, opacity 0..1, visible booleano e geometria:
- rect/ellipse: box [x,y,w,h] em pixels;
- polygon: points [[x,y],...];
- bezier: start [x,y], segments [[cx1,cy1,cx2,cy2,x,y],...], contorno fechado.
Ordem do fundo para frente. Coordenadas X direita, Y baixo. Limites locais do protótipo: 16–512 px, 128 camadas, 64 pontos por polígono, 16 segmentos cúbicos por camada. Não são limites do treinador.

Resposta: cena, hash, PNG RGBA base64 com SHA-256, função TypeScript drawAsset(ctx), flags de revisão. O servidor e o TS usam a mesma aproximação poligonal; antialias e composição podem variar por renderizador. O Canvas de edição usa curvas nativas. Não alegar paridade pixel a pixel. O TS não depende de Paper.js nem de Phaser e pode ser usado com um contexto Canvas 2D.

A edição local continua volátil, com desfazer/refazer e exportação JSON explícita. A API de preview continua stateless. Sessões compartilhadas são opcionais e persistentes, conforme abaixo. Integração MCP, histórico de operações para corpus, gradientes, máscaras e Paper.js permanecem pendentes. Não aprova arte, não cria datasets, não inicia treino, não modifica VPS.

## Validação
python -m unittest tests.test_drawing_lab (ou discover -s tests -p test_drawing_lab.py).
Revisar no navegador: adicionar/ocultar/reordenar camada, editar receita, desfazer/refazer, autenticar API, exportar TS e PNG. Validar equivalência visual antes de integrar ao Terrania. 

## Sessões compartilhadas (etapa 2)

- GET /api/v1/drawing-lab/sessions/{id}: consulta o snapshot atual; 404 se inexistente, sem criar banco.
- POST /api/v1/drawing-lab/sessions: corpo {"id":"slime-001","expected_revision":0,"scene":{...}}. Revisão zero cria; atualização exige a revisão atual. Conflito retorna HTTP 409 e current_revision. Resposta A7_DRAWING_SESSION_V1 com id, revision, scene e flags de não aprovação.
- O navegador consulta a cada 1,5 s enquanto visível, aceita alterações remotas apenas se não houver edição local pendente; conexão inicial exige carregar explicitamente uma sessão existente. Publicação sempre explícita. Desconectar não apaga o desenho local. O carregamento remoto confirmado substitui o histórico local. Exporte JSON antes de descartar trabalho.
- SQLite separado em drawing-lab.sqlite3 sob a raiz configurada, criado somente em escrita explícita. Transação BEGIN IMMEDIATE evita sobrescritas concorrentes. Guarda somente último snapshot, não histórico de treinamento. Mesmo Bearer token existente, escopo compartilhado entre operadores autorizados; não há ACL por sessão. Não expor publicamente nem usar como canal de execução arbitrária.
- Para agente autorizado: consultar, editar cena, publicar com expected_revision e repetir; renderizar pela API de preview quando necessário. O navegador acompanha a cena, não o PNG CPU automaticamente. O MCP ainda não foi conectado.
