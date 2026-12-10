# V0.6.5 — fila persistente local

SQLite embutido no Python, em jobs/queue.sqlite3 no mesmo volume da biblioteca. Sem servidor SQL, daemon, Redis, Docker adicional ou novo runner. CLI Linux (flock); dados locais confiáveis. A fila não inicia ao importar módulos, atualizar o código, criar um job ou subir uma imagem. Um operador inicia explicitamente run-next, que processa um trabalho em primeiro plano; vários workers explícitos podem operar trabalhos diferentes, sem quota nova. Se dois workers disputarem o mesmo primeiro job, um pode sair com erro de lock; chamar novamente quando conveniente. A fila não substitui o catálogo imutável.

Exemplo request.json:
```json
{"operation":"generate","parameters":{"name":"anatomy-002","kind":"anatomy","count":1000,"size":96,"recipes_only":true}}
```
Treino: {"operation":"train","parameters":{"dataset":"anatomy-002","run":"anatomy-model-002","epochs":25}}.
Os parâmetros são os mesmos do gerenciador Python, sem comandos shell arbitrários. A validação completa ocorre no gerenciador.

```sh
python -m a7_dataset.job_queue --root /data/library enqueue --job job-001 --request request.json
python -m a7_dataset.job_queue --root /data/library list
python -m a7_dataset.job_queue --root /data/library run-next
python -m a7_dataset.job_queue --root /data/library show --job job-001
```

Estados queued/running/completed/failed/cancelled/interrupted; cancel só para queued. Progresso real por candidato gerado (cada etapa/split) e época de treino concluída; exportação, preparação, validação e publicação são fases sem percentual estimado. Atualizações de progresso são agrupadas em aproximadamente um segundo para reduzir I/O, sem reduzir trabalho ou limitar recursos. A consulta pode ser feita por outro processo no mesmo volume. Erros e horários ficam no registro, inclusive falhas sem saída publicada. O resultado aponta para o ID do catálogo, não inclui pesos. Exit 1 para trabalho falho/interrompido, 2 para erro operacional. Não é monitoramento de CPU/RAM em tempo real.

Após encerramento abrupto o estado pode continuar running. O operador usa recover --job ID para registrar interrupted apenas se o lock do worker estiver livre. Não reexecuta, não remove temporários, não mata processos. Se o resultado foi publicado antes da interrupção, consultar catálogo e preservar resultado; nova tentativa requer ID de job e saída novos. Sem retry automático. A fila registra versão de entrada e versão de execução; mudanças de contrato exigem revisão antes de executar pedidos antigos.

Workflows manuais V0.6.4 permanecem independentes e ainda não passam pela fila. Usar CLI explicitamente em container existente com volume persistente; treino requer imagem training. Nenhum deploy ou execução VPS realizada por esta alteração. Próximos passos: painel/API local, controles de operação e homologação real.
