# Chat experimental do A7

/chat é uma interface de completamento, não um agente. Não executa código,
não chama ferramentas e não treina nem muda o modelo ativo. O histórico é
visual e fica somente na página em memória; cada mensagem é avaliada sozinha.
A API POST /api/v1/model-chat é pública e não exige token. As demais rotas
da API, incluindo geração de dataset e treinamento, mantêm a autenticação.
Pedidos com Origin de outro site são rejeitados.

## Como distinguir os dois formatos

O caminho padrão é o checkpoint JSON legado, limitado a 2,2 milhões de
parâmetros. O rótulo `Checkpoint N` mostra o **passo de treino**, não o
número de parâmetros. O perfil A7 de 24.993.539 parâmetros precisa de um
arquivo NPZ próprio e de ativação explícita; o suporte no código não significa
que a VPS esteja usando esse perfil. Com o formato NPZ ativo, o chat indica
`Pesos A7 25M` em vez de um passo de treino.

### Configuração do checkpoint legado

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

## A7 25M (ativação explícita)

Monte uma revisão do Asset Forge com `twenty_five_million.py` e **um**
export de pesos `A7_25M_NPZ_V1` validado, em volumes somente leitura. Defina
`A7_CHAT_CHECKPOINT_FORMAT=A7_25M_NPZ_V1`. Neste modo,
`A7_CHAT_CHECKPOINT_PIN` é o SHA-256 dos **bytes do arquivo NPZ**, diferente
do pin canônico do checkpoint legado. O arquivo não informa o passo de treino.
O chat usa apenas os pesos indicados, sem roteador, fallback ou troca automática.
Sem essa variável, o formato e os limites legados não mudam.

Valide memória e tempo de resposta com o artefato escolhido antes de ativar
na VPS. Para retornar ao checkpoint legado, remova a variável de formato e
restaure o par anterior caminho/pin. Nenhum peso acompanha a imagem.
