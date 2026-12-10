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

Para o fallback, o publicador deve ler **apenas** o resultado de exportação,
nunca montar a raiz de modelos ou o arquivo de credenciais. Use um
repositório privado confirmado no início de cada execução, GitHub App
instalado somente nele (Contents: write para publicação, Contents: read
para clientes consumidores). Sem token de destino em workflow público.
Dispare a partir de um evento autenticado do gerenciador após conclusão
atômica, não de `pull_request`, e deixe desativado até confirmação do
runner, visibilidade e credenciais. O índice precisa guardar os caminhos
por checkpoint e uma referência `latest`; mantenha o histórico e jamais
adicione NPZ, saídas de terminal ou segredos. Verifique os PNGs e hashes
após upload. Não está instalado, habilitado ou homologado neste PR.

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
- Testes da integração: `tests/test_observability.py`.
