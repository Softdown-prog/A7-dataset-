# V0.8.1 — revisão de qualidade antes da expansão

V0.8.0 (887f03f) teve ambos os CIs verdes. Inspeção real de 18 PNGs de treino (seis por perfil) dos artefatos wood 16449593579, foliage 16449638492 e rock 16448659687, run 48634970826. Madeira apresentou raízes muito finas, junções rígidas, anéis e fibras regulares. Arbustos/rosetas esparsos, nervuras pequenas e transições de profundidade muito abruptas. Rock-v1 já contém volume e quebra multiescala de musgo; preservar como baseline, não declarar qualidade final. Não usar famílias de validação/teste para escolher mudanças. Não inferir qualidade artística por loss ou dispersão RGB. Seis hashes RGBA decodificados foram conferidos contra train.jsonl e fixados como sentinelas; não são garantia de ausência de regressão para todos os seeds ou ambientes.

Candidatos versionados: wood-v2 (A7_ORGANIC_WOOD_RECIPE_V2/BATCH_V2/SAMPLE_V2) adiciona união suave no suporte sobreposto de casca, taper e buttresses de raízes mais variados, fibras deformadas, anéis irregulares e escurecimento de contato aproximado. foliage-v2 (A7_ORGANIC_FOLIAGE_RECIPE_V2/BATCH_V2/SAMPLE_V2) usa ramos quadráticos, base na curva e tangente real, folhas mais densas e curvas, pecíolos, normais restritas à parte visível e contato aproximado. Mesmas famílias e splits oficiais que V1, mesmos campos exceto schema e mesma recipe_for para seed explícita. V1 continua caminho separado e verificável. Não são simulação física nem arte homologada. V2 mantém mapas PNG e labels do respectivo V1; renderer e receita novos, não alterar consumidor sem teste. Perfis correlacionados V1/V2 não devem ser combinados como exemplos independentes: protocolo intra-domínio rejeita misturar versões e catálogo unificado deve manter grupos correlacionados.

```sh
python -m a7_dataset.quality_review --seed 729 --size 96 --output out/quality
python -m a7_dataset.organic_batch --profile wood-v2 --count 12 --review --output out/wood-v2
python -m a7_dataset.organic_batch --profile foliage-v2 --count 12 --review --output out/foliage-v2
```

Matriz de revisão gera apenas famílias oficiais train de primitivas classic/extended, materiais sobre elipsoide, objetos v1/v2/diversos, anatomia frontal e quatro perfis orgânicos; uma receita por família/perfil e seed, mais pares V1/V2 nos seeds históricos. Salva PNGs reais individuais, folhas por grupo, receitas, hashes e medidas descritivas. Não mede todo o espaço de variantes, quatro direções, vestimentas, animações, terrenos ou famílias reservadas. Testes de contrato podem exercitar todas as famílias para integridade, mas não selecionar o modelo ou ajustar com métricas de test. CI gera e publica matriz sintética de treino. Revisão visual dos novos candidatos é obrigatória antes de aceitação; não adicionar automaticamente ao corpus publicado. Próximo: avaliar matriz e corrigir limitações restantes das primitivas, objetos, materiais e anatomia por contratos versionados; só depois retomar terrenos. Nenhuma alteração em treinador, VPS ou outro repositório.

O exportador supervisionado também rejeita combinações de revisões correlacionadas wood-v1/wood-v2 ou foliage-v1/foliage-v2 na mesma exportação; versões são avaliadas separadamente.

V0.8.2: matriz anterior recuperada e 49 PNGs verificados. [Acabamento candidato de primitivas e materiais](PRIMITIVE_FINISH.md) congela 11 hashes adicionais e gera pares com suporte preservado; revisão artística pendente.

V0.8.3: 11 pares de primitivas e 12 objetos existentes inspecionados; [acabamento de objetos](OBJECT_FINISH.md) com 12 novas sentinelas e comparações de suporte preservado. Candidatos não aprovados.

V0.8.4: 12 pares reais de acabamento V0.8.3 inspecionados com hashes conferidos. [Refinamento estrutural](OBJECT_STRUCTURE_REVIEW.md) para árvores e casas; não reutiliza mapas de geometria após mudar silhueta. Revisão visual dos novos candidatos pendente.

V0.8.5: seis pares de árvore/casa e três humanoides legados inspecionados. [Revisão anatômica frontal](ANATOMY_FINISH_REVIEW.md) adiciona três sentinelas e nove pares candidatos, revisão visual pendente.

V0.8.6: nove pares anatômicos e matriz orgânica inspecionados, hashes conferidos. [Revisão de rochas](ROCK_FINISH_REVIEW.md) com seis pares candidatos e mapas recalculados; revisão visual pendente.

V0.8.7: seis pares reais de rochas inspecionados, hashes conferidos. [Cobertura de bordas](EDGE_COVERAGE_REVIEW.md) candidata com checklist e 13 pares previstos; sem aprovação automática.
