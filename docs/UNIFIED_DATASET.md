# Proposta: dataset unificado e versionado do A7

**Estado:** desenho de implementação. Nenhum dataset foi publicado no R2 e nenhum gatilho foi ativado por este documento.

## Um catálogo, várias famílias

O Dataset Forge gera e audita os dados. O Asset Forge 2D consome uma **versão fixa** do catálogo e escolhe as famílias e o contrato que seu treinador entende. O dataset é único para o usuário; por baixo, armazena lotes imutáveis, separados por split e contrato. Isso evita baixar ou reescrever o acervo inteiro a cada adição. Não transformar PNGs, mapas e receitas de perfis diferentes em um contrato único.

Primeiro recorte: madeira (`wood-v1`), folhagem (`foliage-v1`) e rocha (`rock-v1`). O `surface-v1` fica identificável como legado; seus exemplos não se somam silenciosamente aos especializados. Depois, adicionar objetos, como baús, e outros contratos à mesma biblioteca. Não contar mapas, renders alternativos ou frames do mesmo asset como exemplos independentes. Usar os exportadores [orgânico V0.7.9](ORGANIC_EXPORT.md) e [supervisionado](SUPERVISED.md) sem modificar seus formatos.

## O que fica onde

- **GitHub público:** regras de famílias e splits, versão do contrato, documentação e receitas de geração autorizadas. Não guardar manifests reais, originais privados, URLs assinadas, credenciais, pesos ou arquivos em massa.
- **R2 privado existente:** manifestos reais e arquivos verificados (PNGs, máscaras, mapas, JSON), sob prefixo dedicado, sem acesso público. Exemplo lógico: `dataset-forge/library/v1/{objects,manifests,releases}/`. Não criar bucket novo. Manter escrita de publicação separada da leitura do treinador. Revisar volume, operações e orçamento antes do primeiro upload; não aumentar o consumo automaticamente.
- **VPS:** gerar/exportar em CPU, reaproveitando o gerenciador e a fila existentes; baixar apenas os lotes e splits selecionados. Drive continua como fonte de referências, não como destino do dataset sintético. Referências reais ficam fora do catálogo inicial.

## Contrato proposto

- **Release imutável:** versão, versão anterior, hash do índice, versões de produtor e schema, lista de manifests por perfil/família/split, contagem aceita e bytes. Cada manifest tem SHA-256. Nada no GitHub público precisa indicar caminhos privados concretos.
- **Registro de amostra:** ID canônico, grupo de origem, categoria, família de fórmula/template, perfil, contrato nativo, split, SHA do gerador, seed, hash da receita, hash do raster decodificado e objetos com SHA-256, tamanho e papel. Preservar a proveniência e os mapas opcionais; não usar esses metadados como features. Variações correlacionadas herdam o grupo de origem (mesma receita-base, identidade, sequência ou render alternativo).
- **Separação:** manter famílias OOD integralmente no mesmo split, inclusive entre releases. Entre perfis parecidos, presumir correlação até auditoria explícita; se houver conflito com um holdout já congelado, isolar o novo grupo. Preservar `stratified_rock` em validação e `fractured_mass` em teste. Uma avaliação dentro do domínio exige grupos de seed independentes, sob protocolo separado. O job de treino não recebe manifesto nem objetos de teste; avaliação final usa um job separado depois de fixar o modelo.

## Crescer conforme os commits chegam

1. Implantação e treino continuam independentes. Detectar mudanças relevantes na geração ou especificações de lote na `main`, exigir checks verdes para o SHA e montar uma **proposta de lote** (perfil, famílias, seed, quantidades e versão). Commit de docs ou refatoração sem mudança de dados não gera lote. Nenhum push comum acessa segredos, publica dados ou inicia treino.
2. Após autorização explícita do operador, reaproveitar a fila e o gerador da VPS para produzir **só o lote novo**. Identificar o pedido por hash da especificação canônica, SHA e ambiente fixado; repetição do mesmo pedido deve ser inócua. Não substituir gerações antigas.
3. Validar contratos e hashes, detectar duplicatas por receita e raster normalizado contra o catálogo já publicado, sinalizar quase duplicatas e auditar grupos/splits com os manifests em uma tarefa separada do treinador. Registrar rejeições sem rebaixar critérios.
4. Enviar e conferir todos os objetos antes de publicar o índice de release. Uma falha não altera o catálogo visível aos treinos; reexecução reutiliza objetos já íntegros. Publicar com escritor único ou atualização condicional para não perder lotes concorrentes. Versões anteriores continuam selecionáveis.
5. Treinar explicitamente na CPU a partir de versão + famílias + contrato. Registrar no relatório SHA do catálogo e dos manifests selecionados, SHA do treinador, seed, contagens por split, métricas contra o baseline e recursos. Não promover pesos automaticamente. Família incompatível com o treinador deve falhar com diagnóstico, em vez de cair silenciosamente no formato legado.

## Critérios para o primeiro piloto

- Dois lotes pequenos de madeira, folhagem e rocha, somados no mesmo catálogo; regenerar um deles, conferir que a contagem não dobra.
- Introduzir duplicata cruzando splits e conferir rejeição; simular falha na gravação e provar que a release anterior segue íntegra.
- Selecionar só rocha em uma release congelada; conferir quais arquivos foram lidos, sem abrir teste, e repetir após publicar uma release nova.
- Conferir que um commit apenas documental não dispara geração; validar contagem, bytes e hashes em modo local antes de solicitar a primeira publicação privada.
- Sem alteração do treinamento, VPS ou R2 nesta etapa. O passo seguinte é implementar e validar localmente o montador de catálogo usando os exportadores existentes. A execução real no Asset Forge só entra após validar o consumidor para os perfis escolhidos.

## Progresso V0.8.0

[Corpus orgânico intra-domínio](ORGANIC_IN_DOMAIN.md) implementa o protocolo separado de grupos de seeds para wood-v1, foliage-v1 e rock-v1. Não é release do catálogo unificado nem altera exportadores OOD. Montador local de releases, auditoria entre versões, integração R2 e autorização de publicação continuam pendentes.
