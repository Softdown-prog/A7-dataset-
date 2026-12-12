# Gerador por blocos V1 + Lote 017 (V0.9.16)

Melhoria da ferramenta, não apenas novas receitas. A7_SHARD_PLAN_V1, A7_SHARD_RECEIPT_V1, A7_SHARD_AUDIT_V1. Lista fechada de geradores: smoothing, fantasy_bows, inventory_icons. Reutiliza make(family,seed,index) e contratos anteriores; não muda os lotes publicados. Plano fixa sementes, famílias, intervalos de índices e tamanho máximo de 10000 exemplos por bloco. Identidade prende hash do plano, hash dos fontes Python do pacote e versão Python; alterações exigem novo diretório. Limite de 1 milhão de blocos por plano; capacidade teórica não é benchmark.

Geração limitada explicitamente por --limit, diretório imutável por bloco com data.jsonl e receipt.json, hash SHA-256, contagem e bytes. Estágio temporário e rename no mesmo filesystem; retomada verifica e reutiliza blocos completos, não sobrescreve adulterados. Processo único por diretório, sem scheduler, lock distribuído ou garantia de recuperação após perda de energia; restos .partial podem exigir limpeza manual. Memória de deduplicação durante geração limitada a um bloco; auditoria completa faz replay e usa SQLite temporário em disco para detectar IDs e inputs duplicados entre blocos/splits. Auditoria por split não abre dados do outro split e não prova ausência de duplicatas entre splits. Índice é reconstruído na auditoria, não persistido entre execuções; não deduplica releases diferentes, semelhança visual ou estruturas equivalentes. Retomada revalida blocos existentes e pode ser lenta em grande escala. Nenhum benchmark de RAM, throughput ou disco executado. Não aprovar automaticamente arte/treino.

## Lote 017 — pictogramas de inventário

A7_INVENTORY_ICON_REQUEST_V1 / A7_INVENTORY_ICON_CORPUS_V1 / A7_INVENTORY_ICON_SAMPLE_V1 / A7_INVENTORY_PICTOGRAM_V1. Dez silhuetas abstratas originais: dois símbolos de flecha (rótulos reed e iron do inventário Terrania), distintivos de feixe, aljava, bolsa, fivela, livro, etiqueta, gema e selo. Geometria gráfica 2D de ícones, não projeto de objetos funcionais. Escala independente X/Y, cisalhamento e translação; contornos simples fechados, orientação e área verificadas. Sem partes físicas, encaixe de armas, ornamentos, cavidades ou materiais; não são sprites finais. 1000 exemplos planejados (800 treino, 200 validação, sementes 17001–17004/17901), 50 blocos de 20. Contrato legado build/verify também disponível, não gera um corpus adicional. Lote 017 usa infraestrutura nova; 015/016 são compatíveis por registro, ainda sem execução. 17100 exemplos planejados, 6000 confirmados anteriormente.

```sh
python -m unittest discover -s tests -p test_geometry_shards.py -v
python -m a7_dataset.geometry_shards plan --request workers/plans/shards-017.json
python -m a7_dataset.geometry_shards generate --request workers/plans/shards-017.json --output out/shards-017 --limit 10
# Repetir generate explicitamente até completar os 50 blocos.
python -m a7_dataset.geometry_shards audit --request workers/plans/shards-017.json --output out/shards-017
```

Python 3.11 CPU/stdlib, SQLite da biblioteca padrão. Testes escritos, não executados no GitHub. Nenhuma alteração VPS, treinador, Terrania ou Asset Forge. Próxima fase: testes locais/recibos, medição real e expansão gradual para demais geradores; manter evolução de receitas e ferramentas em paralelo.

## Atualização V0.9.17

Registro ampliado a 18 geradores, catalog e sample; [contrato atualizado](GEOMETRY_CATALOG.md). A exceção do lote 001 preserva deduplicação de programas e condições repetidas. Não retomar diretórios de outra revisão com hash diferente.

Revisão de integridade: auditoria completa rejeita entradas extras (inclusive estágios órfãos) no diretório shards; cada bloco verificado deve conter exatamente data.jsonl e receipt.json. Auditoria de um split continua sem inspecionar blocos não selecionados. Não altera o formato dos registros; a revisão do pacote muda o hash de identidade do plano.

## Leitura para integridade

O relatório de auditoria informa as partições lidas em `integrity_splits_read`.
Quando a auditoria percorre blocos de teste, inclusive no plano completo de
`staff_edits`, `official_test_accessed` é verdadeiro. A verificação de
integridade não ajusta parâmetros nem mede predições. Portanto,
`test_evaluated` permanece falso. Relatórios antigos sem a lista de partições
devem ser interpretados pelo escopo e pelas contagens de cada partição.
