# Dataset de decisões geométricas: cajados

O Dataset Forge gera pares **pedido + receita inicial → edição JSON** a partir do gerador de cajados existente. Não é necessário escrever cada pergunta, chamar um modelo ou renderizar PNGs. A primeira versão é supervisionada por geometria exata: corrigir o centro do ornamento, ajustar a sua largura/altura ou manter o que já está correto. O mesmo enunciado vale para os três casos. Capa, roupa, oclusão e preferências estéticas não estão cobertas por este primeiro gerador.

Cada linha `A7_STAFF_EDIT_EXAMPLE_V1` contém:

- `input`: pedido, geometria anterior, âncora, tamanho solicitado e partes protegidas. Não contém o nome da ação esperada.
- `target`: ação tipada (`translate`, `resize` ou `keep`) e os vértices finais do ornamento. A ação é executada e conferida por replay, com a haste e a coroa intactas.
- `provenance`: perfil, topologia, grupo de seed, índice e ID da receita de origem. Não é entrada do modelo.
- `split`: separação por topologia da coroa e por seeds distintas. Treino tem diamante, forquilha e folha; validação tem estrela; teste tem coroa. As variações de uma topologia não cruzam splits. Não se trata do teste oficial dos geradores anteriores.

Não é o contrato de treino atual do operador. Os arquivos saem como candidatos sem aprovação; não inclua `target`, `provenance` ou splits reservados na entrada de treino. Validar o formato de consumo e comparar com um resolvedor geométrico antes de atribuir ganho à IA.

## Gerar em blocos

Em uma cópia fixa do repositório, com Python 3.11 ou superior:

```sh
python -m a7_dataset.geometry_shards plan --request workers/plans/staff-edits-100k.json
python -m a7_dataset.geometry_shards generate --request workers/plans/staff-edits-100k.json \
  --output out/staff-edits-100k --limit 100
python -m a7_dataset.geometry_shards audit --request workers/plans/staff-edits-100k.json \
  --output out/staff-edits-100k
```

O plano tem 100 blocos de mil: 88 mil exemplos de treino, 6 mil de validação e 6 mil de teste. Isso é capacidade planejada, não um lote pré-gerado. Para ensaiar um bloco, use `--limit 1` em um diretório próprio. Para retomar, repita o comando no mesmo diretório com o mesmo plano, revisão do pacote e versão de Python; os blocos concluídos são verificados e reaproveitados. Não rode dois escritores no mesmo diretório. A auditoria completa refaz a geração determinística, compara os recibos e verifica duplicatas exatas; ela não treina.

Esta etapa reaproveita o CLI em blocos. Não instala workers, não expõe uma nova rota Flask, não inicia CI, não dispara geração na VPS nem publica dados ou pesos.
