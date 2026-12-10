# V0.5.8 — inferência e diagnóstico estrutural de objetos

Carregamento local de weights.npz/report.json de A7_OBJECT_MLP_V1, sem PyTorch, com validação de hash, contrato, arquitetura, membros NPZ, shapes, float32 e valores finitos. O hash não autentica autoria: aceitar apenas modelos locais confiáveis. A V0.5.8 grava suporte de categoria/variante/materiais observados; para pesos V0.5.7 sem essa informação, fornecer --training-corpus apontando ao corpus original. Verifica hash e contagem do treino e lê somente train.jsonl; não usa receitas como fallback. Não altera pesos. O contrato e arquitetura V1 continuam intactos.

Exemplo de pedido (materiais em ordem alfabética):
```json
{"kind":"composition","category":"sword","canvas":96,"variant":"standard","materials":["leather","metal"]}
```
```sh
python -m a7_dataset.object_inference --model-run out/object-pilot --attributes request.json --output out/raw
python -m a7_dataset.object_inference --model-run out/object-pilot --attributes request.json --output out/topology --policy topology
```

Raw é o mesmo argmax anterior. Topology restringe papéis únicos, pai entre slots precedentes e material entre os solicitados, usando apenas os logits do modelo; quantidade de partes, formas, parâmetros e coordenadas de contato não são alterados. Registra quantas escolhas categóricas mudaram em relação ao raw. Não busca uma geometria que funcione, não move contatos, não usa templates nem tenta novamente após falha. Ambas as políticas usam o decoder estrito original, incluindo visibilidade, sobreposição e contato real, e podem rejeitar candidatos. Resultado A7_OBJECT_INFERENCE_V1, PNG/receita/comandos apenas quando válido, código 3 para rejeição, 2 para erro, 0 para candidato. Não sobrescreve saídas.

O relatório novo preserva neural (raw) e acrescenta neural_topology com a mesma validação. A baseline continua independente. Métricas estruturais: quantidade de partes exata, F1 de conjuntos de papéis e arestas pai-filho, IoU médio de partes visíveis alinhadas pelo papel (ausentes/extras valem zero), acerto de forma e material sobre união de papéis, cobertura de arestas de contato do alvo. Todas as médias por exemplo incluem rejeições com zero. Distância de contato em pixels é média sobre arestas coincidentes de candidatos válidos, com contagem explícita; nulo sem coincidências. Não confundir distância com qualidade global: verificar cobertura. Não usar teste durante treino ou seleção de política. Os contatos ainda são pontos raster, não juntas físicas. Nenhuma aprovação artística ou promoção automática.

A paridade NumPy/PyTorch é testada com tolerância numérica; casos de empate ou limiar podem divergir. O suporte não garante qualidade ou generalização para novas categorias. Ainda faltam mais diversidade geométrica e avaliação estrutural OOD.
