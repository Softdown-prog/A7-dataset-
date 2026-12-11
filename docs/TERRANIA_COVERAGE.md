# Inventário de cobertura geométrica — Terrania V1

Fonte fixada: [Terrania e203f27](https://github.com/Softdown-prog/Terrania/tree/e203f2700075f1686ee5f3e3a37659b94cccb364); currículo revisado em [A7 fdccc32](https://github.com/Softdown-prog/A7-dataset-/tree/fdccc32c431d0db52fd42cfe180fcdbeec75daf9). [Inventário JSON](../catalogs/terrania_coverage_v1.json). Auditoria inicial de arquivos/IDs/tipos, não cópia de imagens, fórmulas, dados de combate ou código do jogo. Nenhuma alteração em Terrania/Asset Forge.

| Categoria | Registros |
|---|---:|
| capital_prop | 9 |
| coin | 3 |
| consumable_or_material | 4 |
| creature | 61 |
| food | 3 |
| gear | 37 |
| mount | 10 |
| npc | 34 |
| rare_loot | 10 |
| terrain_kind | 8 |
| weapon_arrows | 2 |
| weapon_bows | 11 |
| weapon_crooks | 4 |
| weapon_staves | 11 |
| weapon_swords | 11 |
| Total | 218 |

137 registros com base genérica relacionada e 81 com lacuna de receita especializada identificada. 58 rótulos de famílias candidatas (não são novas receitas implementadas). Zero identidades homologadas por esta auditoria. Chave composta categoria:id; caminhos de origem fixados no commit; podem existir representações distintas do mesmo objeto entre categorias (ex.: flecha de junco do equipamento e munição). Contagens não equivalem a sprites únicos, entidades ativas no runtime ou famílias de fórmulas. Arquivos set.ts e index.ts não contam como peças. NPCs incluem lista visual e fallback do estábulo, não todo o catálogo. Criaturas são arquivos regionais, não soma de arrays sobrepostos.

## Ordem de trabalho proposta

1. **Equipamento e inventário:** arcos (membros curvos, corda, encaixes), flechas, bordões, roupas com silhueta própria (túnica, calça, capuz, luvas), botas completas, bolsas, livros, joias, recipientes, alimentos e loots raros. Evoluir espada, escudo e elmo já esquemáticos com variantes estruturais.
2. **Criaturas e montarias:** distinguir esqueletos/morfologias de aracnídeos, insetos, cefalópodes, crustáceos, seres gelatinosos, espectros e pinípedes; quatro vistas, apêndices e pontos de sela. Rótulos genéricos no inventário são aproximações para revisão, não classificação anatômica final.
3. **Cenário:** ampliar construções, vegetação, terrenos, transições, mobiliário, interiores e objetos por região. Verificar o que ficou de fora do inventário.
4. **Escala:** só depois de catálogo e validação, planejar shards, índices globais, deduplicação persistente e benchmark CPU/RAM/disco. Não extrapolar 150 entradas de famílias iniciais para cobertura de todos os assets.

Não usar famílias de teste oficial dos perfis legados como treino (ex.: ring e tower); referências indicam existência, não autorização. Cada especialização deverá ter contrato geométrico, variações estruturais, pontos de encaixe, testes, métricas e separação de identidade/topologia. Manter geometria distinta de acabamento e revisão artística. Lotes 007–015 ainda aguardam recibos; total planejado 15000, confirmado anteriormente 6000. Nenhuma geração em massa ou treino iniciado. Inventário é snapshot manual assistido, sem sincronização automática com Terrania; novos commits exigem revisão/diff explícito.

## Escopo ainda pendente

- all monster and mount drop materials and bait IDs
- NPCs outside visual roster and Eron, including other quests
- regional buildings, interiors, ships, docks, furniture, decor and vegetation instances
- biome profiles, terrain transitions and effect geometry
- hero variants and equipment visual motifs
- verify regional creature definitions against runtime exports and aliases
- review individual recipe details and existing Asset Forge coverage separately

## Acompanhamento posterior ao snapshot V1

Lote 016: [arcos de fantasia](GEOMETRY_FANTASY_BOWS.md) implementa onze perfis candidatos associados aos IDs da categoria weapon_bows. A matriz JSON V1 continua baseline histórico; status de homologação permanece pendente. Não declarar 11 lacunas encerradas antes de validar identidade, geometria e revisão visual. Os perfis têm uma topologia compartilhada e não incluem ornamentos ou espessura variável.

Lote 017: pictogramas originais associados aos IDs reed e iron e oito distintivos de inventário; não encerra lacunas de geometria específica nem homologação. Gerador por blocos V1 documentado em [GEOMETRY_SHARDS.md](GEOMETRY_SHARDS.md).

Lote 018: 15 perfis candidatos de cajados/bordões, cinco coroas e três camadas. Sem homologação de identidade, não altera snapshot V1. [Contrato](GEOMETRY_CATALOG.md).
