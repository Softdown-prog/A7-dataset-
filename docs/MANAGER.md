# V0.6.3 — gerenciador central local

O gerenciador é uma CLI síncrona, sem servidor HTTP, daemon, fila ou banco adicional. Não precisa de PyTorch para generate/list. O operador escolhe explicitamente os IDs, categoria, perfil, quantidade e modo; apenas train importa o treinador correspondente. Cada operação concluída é publicada em diretório novo; em falha normal a pasta temporária é removida e não há entrada de sucesso. Interrupção abrupta pode deixar pasta oculta temporária, ignorada pelo catálogo; não removê-la enquanto houver processo ativo. List não executa trabalho, não valida todos os bytes nem modifica dados. O catálogo é local e confiável, não uma sandbox multiusuário.

```sh
python -m a7_dataset.manager --root /data/library generate --id primitives-001 --kind primitive --train-count 1000 --validation-count 200 --test-count 200
python -m a7_dataset.manager --root /data/library generate --id objects-001 --kind object --profile objects-diverse-v1 --train-count 1200 --validation-count 240 --test-count 240
python -m a7_dataset.manager --root /data/library generate --id anatomy-001 --kind anatomy --count 1000
python -m a7_dataset.manager --root /data/library list
python -m a7_dataset.manager --root /data/library train --dataset anatomy-001 --run anatomy-model-001 --epochs 25
```

Primitivas e objetos recebem quantidades de candidatos por split; o exportador existente retém apenas famílias originalmente de treino com seeds disjuntas. Anatomia recebe total e mantém a divisão OOD por proporção. As quantidades efetivas e hashes aparecem no catálogo. Por padrão gera PNGs e mapas; --recipes-only mantém somente receitas. Primitivas podem usar --materials. Preserva limites existentes de formato/lote/auditoria (não cria limites de CPU, RAM, tempo, épocas ou threads). Novas versões não reclassificam os dados antigos. Usar um ID novo para cada execução, incluindo nova tentativa.

Estrutura: datasets/ID/dataset.json, batches e corpus (geometria) ou batch (anatomia); runs/ID/run.json e model/report.json, model/weights.npz. O catálogo registra identidade do dataset, hash de metadados, splits, configuração, versão e horário. Treino verifica hashes de train/validation antes e depois, vincula os pesos ao relatório original e nunca abre test.jsonl. Os treinadores mantêm seus protocolos e métricas. Não declara aprovação artística nem promove pesos. Não há importação automática de lotes/treinos legados ou sincronização R2.

Docker existente: escolher a imagem já construída pelo operador e o volume persistente autorizado. Exemplo, sem criar runner ou alterar infraestrutura:
```sh
docker run --rm -v /caminho/persistente:/data --entrypoint python IMAGEM_TRAINING -m a7_dataset.manager --root /data/library list
```
Trocar list por generate ou train com os parâmetros acima para operação explícita. A imagem generator também atende generate/list, mas não train. O entrypoint antigo permanece. Nenhuma mudança no workflow manual VPS ou no auto-deploy; commits podem disparar apenas smoke existente. A implantação e homologação na VPS ainda são necessárias. Próximos passos: histórico de falhas, fila de trabalhos persistente, painel/API local e importação controlada de acervos existentes.

V0.6.4 acrescenta [workflows manuais separados](VPS_MANAGER.md) para generate, train e list. O workflow piloto anterior continua disponível.

V0.6.5: [fila persistente opcional](JOBS.md), sem mudar operações diretas ou workflows.

V0.7.0: --kind appearance --profile appearance-v1 --count 150 gera corpus frontal independente (mínimo estrutural 15 para cobrir as combinações). Train escolhe experiments.appearance_pilot pelo catálogo. Fila e workflow manual aceitam o perfil sem iniciar treino automaticamente.
