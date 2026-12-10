# V0.8.6 — revisão de rochas e musgo

V0.8.5: ambos os CIs verdes. Artifact 16458840221 (run 48649940418): nove pares anatômicos, todos os mapas e hashes PNG/RGBA conferidos, IoU 0.959360–0.971954; feições discerníveis, menos textura repetitiva, mãos/pés mais largos, membros ainda simplificados. Artifact 16457007013: 49 PNGs da matriz de qualidade conferidos e revisão visual da folha orgânica. Rochas com manchas verdes sobre volume arredondado, pouco contraste estrutural; madeira e folhagem V2 mostram mais preenchimento mas ainda exigem revisão. Nenhuma homologação automática.

A7_ROCK_FINISH_RECIPE_V1: wrapper estrito da receita rock-v1 de família train (weathered_oval/moss_cluster). Mesmo suporte e paleta, campos de facetas angulares, duas fissuras deformadas, ruído multiescala, cavidade local sem fundo, distribuição de musgo condicionada a relevo e cavidades, micro-relevo e sombras locais. Não simula erosão, deposição biológica ou oclusão física. Altura e normais recalculadas. Máscara, materiais, albedo e blend separados. Recoloração preserva geometria, cobertura zero/um explícita. Silhueta preservada nesta etapa; os perfis anteriores não foram editados.

```sh
python -m a7_dataset.rock_finish_review --seeds 729 730 731 --size 96 --output out/rock-finish
```

A7_ROCK_FINISH_REVIEW_V1: seis pares originais, mesmos seeds/famílias, mapas e hashes, IDs agrupados por receita base, dois hashes históricos já congelados reconferidos. Testes de determinismo, mapas, recoloração, extremos de cobertura, cavidade, rejeição de famílias reservadas. Candidatos fora do registro de produção, sem promoção, treino ou leitura de teste/validação para desenvolvimento. Testes adicionados; execução depende do CI. Avaliar resultado real antes de decidir adoção. Próximo: revisão de antialias e cobertura, checklist de aprovação visual, revisar detalhe anatômico/vegetação antes de expansão. Não modificar Asset Forge ou VPS.
