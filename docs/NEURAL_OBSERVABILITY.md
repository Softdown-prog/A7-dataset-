# V6.1: observabilidade neural somente leitura

O catálogo gerenciado do Dataset Forge separa datasets, fila e checkpoints
concluídos. As consultas abaixo não treinam, não iniciam/recuperam jobs,
não escrevem no catálogo, não modificam pesos e não fazem requisições.
O exportador cria uma pasta local de evidências somente com arquivos seguros
para revisão privada. Não executa upload.

```sh
python -m a7_dataset.observability --root /data/library query list_models
python -m a7_dataset.observability --root /data/library query get_training_status
python -m a7_dataset.observability --root /data/library query get_training_history --args '{"kind":"appearance","since":"2026-12-10T00:00:00Z"}'
python -m a7_dataset.observability --root /data/library query get_training_metrics --args '{"checkpoint":"run-a"}'
python -m a7_dataset.observability --root /data/library query get_model_metadata --args '{"checkpoint":"run-a"}'
python -m a7_dataset.observability --root /data/library query compare_checkpoints --args '{"checkpoint":"run-a","other":"run-b"}'
python -m a7_dataset.observability --root /data/library query get_render_preview --args '{"checkpoint":"run-a","index":0}'
python -m a7_dataset.observability --root /data/library query get_dataset_statistics --args '{"dataset":"dataset-a"}'
python -m a7_dataset.observability --root /data/library query get_backup_status --args '{"checkpoint":"run-a"}'
python -m a7_dataset.observability --root /data/library query get_latest_training_report --args '{"kind":"object"}'
python -m a7_dataset.observability --root /data/library query get_system_resources --args '{"checkpoint":"run-a"}'
python -m a7_dataset.observability --root /data/library export --checkpoint run-a --output /review/run-a
```

O índice inclui SHA-256 do recibo, pesos, dataset e splits, perda por época
registrada, métricas de validação e baseline quando existentes. A prévia é
o PNG realmente salvo pelo treinador, validado novamente contra o recibo.
O piloto anatômico não registra PNG; a ferramenta não gera um substituto.
Registros antigos podem não conter SHA Git, uso de disco ou medições da VPS;
esses dados são ausentes, não estimados. Não registra medições novas por
consulta. Backups ficam explicitamente não verificados: falta integrar um
recibo de verificação do R2 da mesma execução. O teste retido não é lido.
Artefatos do piloto legado fora do catálogo gerenciado ainda não são
importados automaticamente.

## Integração com o Painel e o GitHub privado

O MCP existente no Painel tem precedente de leitura em `sac_job_report`
(`docs/SAC_MCP_PROJECT_ROUTER.md` no Painel). Utilize um adaptador que
fixe o diretório no servidor, valide o nome da ferramenta e examine apenas
o retorno estruturado. Não propague caminhos, stderr, dados de autorização,
rotas administrativas ou terminal. O Bridge de compilação atual não
deve ser reutilizado para leitura sem uma política de projetos e uma
identidade de acesso dedicada. O comando local não é um endpoint externo.

Para o fallback, o publicador lê **apenas** o resultado de exportação,
nunca montar a raiz de modelos ou o arquivo de credenciais. O destino fixo é `Softdown-prog/A7-training-evidence`, confirmado pela API
como privado antes da escrita e antes de atualizar a branch. Use GitHub App
instalado somente nesse destino (Contents: write para publicação, Contents:
read para clientes consumidores). Não entregue o token de destino a workflows de PR.
Dispare a partir de um evento autenticado do gerenciador após conclusão
atômica, não de `pull_request`, e deixe desativado até confirmação do
runner, visibilidade e credenciais. O publicador adota `managed/v1/index.json` e `managed/v1/runs/<id>/index.json`,
sem sobrescrever o índice manual. O índice por checkpoint, PNGs e ponteiro
latest são publicados em um único commit por atualização sem force. Em
concorrência, relê a branch e adapta o índice; reenvio idêntico verifica
os arquivos remotos, e reenvio conflitante para o mesmo ID é recusado.
Latest usa a ordem cronológica dos recibos, sem regressão por uma
publicação atrasada. O limite de 500 entradas é do índice de consulta,
não do treinamento. A API confirma os blobs após a publicação.

```sh
# Padrão: valida artefatos locais, sem credencial e sem rede.
python -m a7_dataset.evidence_publish --root /data/library --checkpoint run-a
# Opcional, somente no executor confiável de produção, após aprovar a integração.
# Injetar o token de instalação apenas como segredo A7_EVIDENCE_GITHUB_TOKEN.
python -m a7_dataset.evidence_publish --root /data/library --checkpoint run-a \\
  --compare-to run-anterior --publish
```

Nenhum workflow foi instalado ou habilitado neste PR. Não use a automação
sem runner existente validado, branch confiável revisada, destino mantido
privado e token de curta duração. Não altere a visibilidade do destino
quando houver dados ou publicação em execução. A primeira publicação de
produção exige confirmar a leitura externa e checar visibilidade e hashes.
As prévias e o relatório nunca são enviados ao workflow público.

Para homologar de fora, conecte o GitHub só ao repositório privado e faça
o ChatGPT ler o índice de um treino real, depois o relatório e o PNG
daquele checkpoint. Compare SHA do relatório, identidade dos pesos e
hash do PNG com a saída da VPS. Sem acesso concedido o cliente deve falhar.
Não trate resposta local nem simulação como prova de conexão externa.

## Índice para agentes

- Consulta e exportação: `a7_dataset/observability.py`.
- Proveniência e publicação atômica local: `a7_dataset/manager.py`.
- Estado vivo da fila persistente: `a7_dataset/job_queue.py`.
- Contratos de geração e treino: `docs/CONTRACT.md`.
- Publicador opt-in: `a7_dataset/evidence_publish.py`.
- Testes da integração: `tests/test_observability.py` e `tests/test_evidence_publish.py`.

## Revisão do código

O gerenciador registra `code_revision` quando encontra um checkout Git local
com as fontes de a7_dataset, experiments e os requisitos limpos e o mesmo
SHA no início e no fim da operação. O valor fica nulo em pacotes sem Git,
fontes modificadas e revisões não confirmadas.
