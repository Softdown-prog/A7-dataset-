# Pool de workers de desenvolvimento

Entrada rápida de agentes: ler este arquivo e AGENTS.md. Não é um pool de LLMs, não escreve código sozinho, não é daemon nem fila de produção. Reutiliza geradores existentes sem modificar a fila SQLite do painel (a7_dataset/job_queue.py). Cada tarefa roda em processo Python independente, recebe parâmetros tipados e devolve resultados JSON, hashes e artefatos. Sem shell livre, rede, treinamento, deploy ou alterações no Asset Forge/VPS. O worker tests executa somente o comando fixo de unittest.

| Plano | Tarefas |
|---|---|
| smoke | index, foundations (20), geometry (38) |
| audit | index, tests |
| review | index, quality (matriz real de famílias train) |

```sh
python -m workers.pool list
python -m workers.pool run --plan workers/plans/smoke.json --output out/workers-001
python -m workers.pool status --output out/workers-001 --verify
```

GitHub Actions: workflow Dataset development workers, Run workflow, escolher smoke/audit/review. Também dispara smoke quando o arquivo workers/plans/smoke.json é alterado na main. Consultar status pelo SHA do commit/run e baixar artifact dev-workers. Não depende de runner VPS. Não é mecanismo para executar comandos arbitrários enviados pelo chat. Para ampliar capacidades, implementar uma função tipada em tasks.py, testes e um plano autorizado. Não alterar presets para burlar regras de split.

Cada job possui diretório separado e recibo com PID, duração, resultado, erro e inventário de arquivos com SHA256. summary.json é atualizado a cada tarefa concluída e contém resultados compactos. Planos são independentes: uma tarefa não consome saída de outra; validação de um corpus ocorre dentro do mesmo worker. Pool padrão usa o menor entre número de jobs e CPUs disponíveis; --workers permite configuração explícita positiva. Sem quotas próprias de CPU/RAM ou quantidade de exemplos. Os limites do runner e dos geradores originais continuam válidos.

Falha preserva evidências; run retorna código não zero, sem promoção, sem retry automático, sem sobrescrever diretórios. Interrupção pode deixar summary running ou jobs queued; consulte os recibos, reexecute com novo ID/diretório. Não há retomada automática nem monitor persistente de progresso por amostra. Status verifica hashes existentes, não reexecuta tarefas nem prova aprovação artística. Artefatos temporários por 7 dias. Não misturar dados privados/pesos com estes resultados públicos sintéticos.

Para agentes: use index.json para descobrir arquivos/símbolos e seus números de linha; leia apenas os módulos relevantes. Delegue geração e auditoria aos workers, preserve análise humana e desenho de novas fórmulas. O pool não substitui autorização para commits, geração maior, treino ou promoção.

Plano curriculum-002: index + transforms (1000 relações afins/Bézier). Workflow Geometry curriculum batch 002 dispara somente com pedido explícito no caminho do plano ou execução manual. Recibos do pool e corpus por 30 dias; não treina.

Plano curriculum-003: index + relations (1000 relações de segmentos, círculos e retângulos). Workflow Geometry curriculum batch 003, artefato por 30 dias. Sem treino.

Plano curriculum-004: index + volume (1000 sólidos e projeções ortográficas). Workflow Geometry curriculum batch 004, artefato por 30 dias, sem treino.

Plano curriculum-005: index + assemblies (1000 composições semânticas). Workflow Geometry curriculum batch 005, artefato por 30 dias; sem treino.

Plano curriculum-006: index + articulation (1000 lições de pose planar). Workflow Geometry curriculum batch 006, artefato por 30 dias; sem treino.

Plano curriculum-007: index + contours (1000 lições de contornos articulados). Workflow Geometry curriculum batch 007 somente manual, artefato por 30 dias; sem treino.

Plano curriculum-008: index + vegetation (1000 lições de hierarquias de plantas). Workflow Geometry curriculum batch 008 somente manual; sem treino.

Plano curriculum-009: index + relief (1000 lições de rochas e terrenos). Workflow Geometry curriculum batch 009 somente manual; sem treino.

Plano curriculum-010: index + composition (1000 lições de cenas com restrições). Workflow manual; sem treino.

Plano curriculum-011: index + union_contours (1000 lições de união ortogonal). Workflow manual; sem treino.

Plano curriculum-012: index + offsets (1000 lições de expansão/contração ortogonal). Workflow manual; sem treino.

Plano curriculum-013: index + bezier_contacts (1000 lições de contatos Bézier racionais). Workflow manual; sem treino.

Plano curriculum-014: index + curved_cutouts (1000 lições de cavidades e entalhes Bézier). Workflow manual; sem treino.

Plano curriculum-015: index + smoothing (1000 lições de suavização seletiva). Workflow manual; sem treino.

Plano curriculum-016: index + fantasy_bows (1100 lições de ícones de arco). Workflow manual; sem treino.

Plano shards-017.json usa CLI tipada a7_dataset.geometry_shards, não o pool existente. Execução manual limitada por --limit; audit completo antes de considerar corpus válido. Ver docs/GEOMETRY_SHARDS.md.

Plano shards-018.json, catálogo e sample no CLI a7_dataset.geometry_shards, registro fechado de 18 geradores. Execução manual.
