# V0.6.0 — anatomia procedural frontal

Gerador original separado das receitas de primitivas e objetos. Humanoides estilizados vestidos, em vista frontal ortográfica; cabeça e pescoço, tronco e pelve, braços superiores, antebraços, mãos, coxas, canelas e pés, bilateralmente. São 16 partes identificadas e 15 conexões. Não são modelos 3D, anatomia médica ou personagens prontos para produção.

Cada receita A7_ANATOMY_RECIPE_V1 preserva a hierarquia e âncoras normalizadas, parâmetros das superfícies analíticas, luz e contatos raster verificados. O gerador usa proporções, variações de pose estática e materiais originais. Contatos devem pertencer à interseção das máscaras do pai/filho e estar a até 3 pixels da âncora arredondada. Nenhuma parte pode ficar totalmente oculta, desconectada ou tocar a borda. Até 32 propostas determinísticas por amostra, sem substituir por dados de treino antigos. Os contatos são apenas supervisão 2D, ainda não são rig ou IK.

```sh
python -m a7_dataset.anatomy_batch --count 1000 --seed 729 --size 96 --output out/anatomy
```

Lotes independentes: train.jsonl, validation.jsonl, test.jsonl com pedidos, receitas, proveniência e hashes. PNG RGBA, máscara, profundidade 16 bits (altura local normalizada a 1), normais RGBA e mapa L de partes visíveis. --recipes-only omite todos os mapas e PNGs. Cada família tem split fixo: balanced/slender/sturdy no treino, compact na validação, long_limbed no teste. Mede extrapolação de proporções em topologia compartilhada, não generalização estrutural inédita. O gerador não treina nem usa o teste para ajustar pesos. A quantidade é configurável; o mínimo de 5 garante um exemplo de cada família. Tamanhos 64..256 são o contrato raster, não limites de CPU/RAM. O código não envia dados ou pesos.

O contrato de anatomia é independente dos treinadores de primitivas/objetos. Próximos passos: direções reais, poses e avaliação visual. Os conjuntos anteriores permanecem inalterados. Não promover dados ou candidatos automaticamente.

V0.6.1: [representação de esqueleto e exportação verificada por split](ANATOMY_RIG.md) disponíveis. V0.6.2 acrescenta [treinador de esqueleto](ANATOMY_PILOT.md), não de aparência.
