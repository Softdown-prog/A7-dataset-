# Chat experimental do A7

/chat é uma interface de completamento, não um agente. Não executa código,
não chama ferramentas e não treina nem muda o modelo ativo. O histórico é
visual e fica somente na página em memória; cada mensagem é avaliada sozinha.
A API POST /api/v1/model-chat é pública e não exige token. As demais rotas
da API, incluindo geração de dataset e treinamento, mantêm a autenticação.
Pedidos com Origin de outro site são rejeitados.

Para habilitar, o operador monta a revisão do Asset Forge que exportou o
checkpoint e o checkpoint em volumes apenas de leitura. Inclua a raiz do
checkout em PYTHONPATH e configure A7_CHAT_CHECKPOINT (caminho absoluto no
contêiner) e A7_CHAT_CHECKPOINT_PIN (SHA-256 canônico do recibo, não o hash
do arquivo bruto). Não use seletores automáticos de novos checkpoints.
Nenhum checkpoint é incluído na imagem. Sem configuração, a página
informa que não há modelo conectado.

Use um processo servidor por contêiner: a inferência carrega o modelo sob
demanda, limita entrada e saída e permite apenas uma geração por processo, com intervalo mínimo de dois segundos após cada resposta.
Para checkpoint experimental de código, prefira prefixos curtos de código
e não trate o texto gerado como resposta factual nem como código validado.
