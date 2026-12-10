# V0.6.4 — operações manuais via GitHub Actions

Três workflows disponíveis na aba Actions, todos somente workflow_dispatch na main, nenhum gatilho de push:

- VPS dataset generate: ID novo, perfil extended/objects-v2/objects-diverse-v1/anatomy-v1, seed, tamanho, quantidades, modo recipes-only e materiais opcionais no extended. Para anatomia count é o total e validation_count/test_count não são usados: a divisão é fixa por família. Para os demais perfis count é candidato de treino e os outros dois campos são candidatos de validação/teste. Os valores são configuráveis, não quotas de recursos. Geração não carrega PyTorch nem inicia treino.
- VPS dataset train: ID de dataset existente e ID novo de treino, épocas, batch, seed e threads opcional (vazio usa runtime). Escolhe o treinador pelo catálogo; não gera dados, não abre test.jsonl e não promove pesos.
- VPS dataset catalog: leitura somente do catálogo, volume read-only; se o diretório ainda não existir, retorna catálogo vazio sem criá-lo. Não lê arquivos de treino ou teste.

Informar o label real de um runner self-hosted autorizado para este repositório. Nenhum runner é instalado, registrado ou reconfigurado. Se não houver runner autorizado, o job pode ficar na fila; conferir antes do dispatch. O workflow não controla os limites inerentes ao GitHub Actions ou ao host.

Usam o Dockerfile existente, target generator para gerar/listar e training (PyTorch 2.9.1 CPU) para treinar. Imagens versionadas por SHA, containers de operação descartáveis, sem parar containers existentes. Sem chmod/chown, sem limites extras de CPU/RAM/threads/duração, sem deploy automático e sem upload de datasets ou pesos. O volume padrão é `$HOME/a7-dataset-runs/library`, ou `$A7_DATASET_RUNS_DIR/library` quando definido no ambiente do runner. Se o operador já possui uma biblioteca persistente autorizada, definir `A7_DATASET_LIBRARY_DIR` no ambiente desse runner ou executar explicitamente a CLI com o caminho existente. Não presumir que o caminho padrão seja o volume usado pelo piloto legado; confirmar com o responsável pela VPS antes de executar. Não há migração ou importação automática.

Exemplo de ordem: executar generate com ID objects-001; consultar catalog; executar train com dataset objects-001 e run objects-model-001; consultar catalog novamente. Logs mostram recibos JSON e duração total do comando; relatório detalhado fica no volume. Gerar e treinar são decisões independentes do deploy/commit. O antigo VPS neural pilot permanece intacto. O CI normal testa o roteamento com Docker simulado e os treinadores com pequenas fixtures; não é execução real no runner VPS. A primeira homologação deve começar por catalog com o label e caminho confirmados.

V0.7.0: appearance-v1 também está disponível. count é total, validation_count/test_count não usados; train seleciona o quarto treinador por ID. Sem novo runner ou alteração de permissões.

O proprietário informou a instalação do MCP do Dataset Forge. Antes de operar infraestrutura, ler [MCP.md](MCP.md), recuperar a integração existente e verificar acesso autorizado; não criar outro servidor ou runner.

Canal opcional separado de render de assets públicos por arquivo JSON: [ASSET_REQUESTS.md](ASSET_REQUESTS.md). Não dispara geração de datasets/treino nem usa biblioteca persistente; VPS desabilitada até configuração explícita do operador.
