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
