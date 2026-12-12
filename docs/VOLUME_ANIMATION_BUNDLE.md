# ZIP de revisão animada — A7_VOLUME_ANIMATION_BUNDLE_V1

Empacota um atlas A7_VOLUME_PASS_ATLAS_V1 já existente. Não renderiza novamente, não modifica a sequência nem o atlas, não inicia treino.

```sh
python -m a7_dataset.volume_engine.volume_animation_bundle export --source out/walk-atlas --output out/walk.zip
python -m a7_dataset.volume_engine.volume_animation_bundle verify --archive out/walk.zip
```

Conteúdo: atlas.json, source-animation.json, recipe.json, clip.json, request.json, mask_spec.json quando presente, rig.json (cópia canônica de recipe.rig), oito PNGs nativos por page-NN, bundle.json com inventário SHA256 e tamanho dos demais membros. Preserva todos os bytes dos atlas, inclusive PNG16, sem nova codificação. Quadros individuais não são duplicados; source-animation.json continua um recibo da sequência original. Coordenadas, duração, loop, câmera, profundidade compartilhada, materiais e grupos de máscaras permanecem no atlas.json. Height analítico indisponível.

Valida contratos, paginação, identidade dos inputs, recibos de frames, headers dos PNGs e hashes das páginas enquanto copia. Lê blocos de 1 MiB; ZIP_STORED, ordem e timestamps fixos, ZIP64 habilitado. Até 80 MiB por PNG, 2 MiB por JSON e 4 GiB de payload (limites defensivos, não medição). Reabre e verifica inventário, hashes, CRC pelo leitor ZIP, formatos e correspondência com o atlas antes de publicar; verificação não extrai membros. O SHA256 do ZIP é retornado pelo CLI. Não é assinatura, não autentica a origem externa nem compara cada tile com a sequência ausente. O diretório original deve ficar estável durante exportação. Staging no mesmo diretório da saída, publicação sem substituir via hard link (requer filesystem com suporte), limpeza em falhas. Espaço de disco precisa comportar o ZIP temporário; sem Base64 ou armazenamento integral na RAM.

Escopo CLI local, sem endpoint de download de arquivos grandes, sem novos serviços. Revisão necessária, flags de arte/treino/runtime falsas. Testes escritos para pacote real paginado, integridade, PNG16, rig, determinismo, corrupção, limpeza e membros inesperados; não executados nesta etapa. Sem CI, deploy, treinamento ou homologação. Próximo: validação de execução dos contratos gráficos e integração controlada ao painel.

## Revisão de integração

O verificador de ZIP usa agora a mesma função de inventário semântico da exportação, sem extração. Confere novamente geometria de paginação, unicidade/posição de frames, identidades dos recibos, direções, timing e intervalo de profundidade, além dos hashes. Testes de mutação de recibos com hashes recalculados adicionados. Isso não equivale à autenticação externa do pacote.
