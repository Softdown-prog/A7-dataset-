# Plano de expansão A7 — 1 a 3 milhões de exemplos

Meta indicativa do proprietário: aproximadamente 1–3 milhões de exemplos úteis para assets de alta qualidade. Não é estimativa comprovada de suficiência de dados nem autorização de treino/geração em massa. A primeira fase de 10 mil lições geométricas é a fundação; 6000 confirmados e 4000 ainda pendentes de recibo nesta revisão.

## Distribuição indicativa máxima (não quotas obrigatórias)

| Área | Meta de 3 milhões |
|---|---:|
| Fundamentos geométricos | 150000 |
| Curvas e silhuetas | 250000 |
| Composição de objetos | 300000 |
| Anatomia e criaturas | 400000 |
| Vegetação e terrenos | 300000 |
| Equipamentos e construções | 300000 |
| Cores, materiais e texturas | 500000 |
| Iluminação e sombras | 400000 |
| Composições completas | 400000 |
| Total | 3000000 |

A distribuição é hipótese inicial, ajustar por ablação, cobertura e ganho no consumidor. Não contar renders repetidos ou variações triviais como novas capacidades. Preservar separação entre geometria, associação visual e acabamento. As últimas três áreas dependem de contratos visuais posteriores; não são produzidas pelos dez lotes atuais.

## Marcos e critérios de avanço

10 mil: concluir execução e auditoria dos lotes existentes; congelar baseline e hashes.
100 mil: ampliar topologias, proporções, operações e restrições independentes; shards pequenos e benchmark local de bytes/amostra, exemplos/s, RAM e disco.
500 mil: validar diversidade estrutural, cobertura de famílias e dificuldades, deduplicação entre shards, replay e associação visual por ID com split preservado.
1 milhão: comparar com marcos menores sob o mesmo orçamento de treino e protocolo, avaliação de estrutura inédita e revisão visual independente.
2–3 milhões: expandir somente categorias com ganho marginal demonstrado; não escalar automaticamente para completar uma quota.

## Requisitos para implementação posterior

- Manifesto versionado de release, revisão do gerador, versão Python, contrato de cada família, intervalos globais de seed/índice sem sobreposição; shards imutáveis por split e família com hashes e contagem.
- Geração incremental em CPU e memória limitada, gravação atômica por shard, retomada de shards completos verificados; índice de deduplicação persistente, sem manter milhões de hashes em RAM. Não publicar corpus/pesos no Git.
- Deduplicação exata e aproximações geométricas/visuais separadas; família/topologia/identidade de origem não atravessam avaliação OOD. Manter conjunto de teste oficial intocado. Validação intra-domínio por seed não prova generalização estrutural.
- Estimar armazenamento com tamanho médio real, não assumir que JSON é sempre pequeno. Por exemplo, 3 milhões x 10 KB = 30 GB antes de compressão; 50 KB = 150 GB. Medir antes de solicitar geração. Renderizar sob demanda quando adequado, manter cache e PNGs aprovados separados; orçamento explícito de CPU/RAM/disco e backup.
- Relatórios separados por capacidade, métricas de acerto geométrico, diversidade, baselines, erros por família e qualidade visual; avaliação do treinador pela frente responsável. Sem promoção automática.

Este documento é planejamento: não implementa sharding, agendamento, render sob demanda nem treinamento. Nenhuma geração de milhões iniciada. Próxima implementação recomendada: catálogo de topologias e planejador de shards com auditoria, primeiro piloto de 100 mil após validação dos dez lotes.

## Extensão exploratória (50–100 milhões)

O proprietário levantou a possibilidade de 50–100 milhões, sem fixar nova quota. Priorizar inventário de cobertura Terrania, famílias e topologias originais, não multiplicar seeds para alcançar um número. 10/50/100 milhões são hipóteses após os marcos menores, condicionadas a ganho, custo e capacidade; não autorizam geração maciça. A 10 KB por exemplo, 100 milhões representam 1 TB decimal bruto. Avaliar geração determinística sob demanda, shards, deduplicação persistente e orçamento antes de escalar. Lote 011 amplia as operações de contorno, não implementa o sistema de escala.

## Cobertura antes de escala

[Inventário Terrania V1](TERRANIA_COVERAGE.md) é a primeira matriz parcial de identidade → família candidata → lacuna. Não multiplica topologias automaticamente, nem autoriza famílias reservadas. Completar fontes pendentes e priorizar receitas específicas antes de quantificar a capacidade de 100 milhões.

## Implementação inicial V0.9.16

[Gerador por blocos V1](GEOMETRY_SHARDS.md) implementa geração limitada, retomada e auditoria global SQLite para três geradores. Ainda falta benchmark, execução, ampliação do registro, deduplicação entre releases e agendamento. Não há geração massiva autorizada.

V0.9.17: catálogo e geração individual sob demanda, 18 geradores registrados, adaptação de identidade histórica das fundações. Sem benchmark ou geração de milhões. [Contrato](GEOMETRY_CATALOG.md).
