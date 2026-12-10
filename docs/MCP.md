# MCP do Dataset Forge — continuidade entre sessões

Registro de integração e retomada, 10/12/2026. O proprietário informou que já foi instalado um MCP para o Dataset Forge (também chamado Asset Dataforge), repositório Softdown-prog/A7-dataset-. Não confundir com o MCP do Asset Forge 2D (Softdown-prog/A7-forge-2D-) ou com o conector GitHub. O MCP instalado deve ser reaproveitado. Não instalar outro servidor, registrar runner, alterar permissões ou abrir portas por conta própria.

## Estado e evidência

| Item | Estado registrado |
| --- | --- |
| MCP dedicado ao Dataset Forge | Instalação informada pelo proprietário; descoberta de ferramentas e consulta remota não confirmadas nesta sessão |
| Endpoint, transporte, identificação do serviço/container | Não verificados nesta sessão; recuperar da configuração autorizada existente ou do Dot |
| Bridge/Painel VPS | Infraestrutura existente a inspecionar/reutilizar; não presumir que exponha as ferramentas abaixo |
| GitHub privado de evidências A7 | Consulta externa via conector GitHub confirmada: README e index.json acessíveis, índice A7_TRAINING_EVIDENCE_INDEX_V1 com um registro |
| Publicação automática pós-treino | Segundo o README privado, ainda desativada; captura existente manual verificada |
| Painel web | Flask/Jinja2, API v1 autenticada; não é por si só servidor MCP |

Esta documentação não declara homologação de MCP remoto. O catálogo de ferramentas desta sessão oferecia GitHub, mas não o MCP especializado. A ausência em uma sessão não prova que o servidor esteja desligado ou não instalado. Não publicar detalhes privados ou resultados internos no repositório público. O identificador exato do repositório privado e a consulta de exemplo ficam no README privado; recuperar via conector autorizado ou solicitar ao Dot se necessário.

## Retomada obrigatória em nova sessão

1. Ler AGENTS.md, este documento, README.md e roadmap. Conferir a revisão da main e CIs antes de editar.
2. Descobrir as ferramentas MCP disponíveis no cliente atual e selecionar a integração Dataset Forge já existente. Consultar a identidade do servidor, recursos e operações realmente anunciadas; não inventar nomes, argumentos ou URLs. Se não estiver disponível, informar que esta sessão não tem acesso ao MCP, sem reinstalar nada.
3. Consultar somente leitura, inicialmente catálogo/status e último relatório, usando o modelo/run/checkpoint correto. Confirmar resposta de cliente externo autorizado, com identidade do artefato, data da consulta e hashes quando disponíveis. Resposta local, CI sintético e status de conexão não equivalem a evidência real de treinamento.
4. Se o MCP não puder ser usado, consultar o índice privado A7 via conector GitHub já autorizado (index.json, README.md, relatório e PNG referenciados). Não publicar nem mover essas evidências para repositórios públicos. Distinguir captura manual, atualização automática, treino real e smoke.
5. Atualizar este documento quando houver mudança comprovada; registrar aqui apenas estado operacional não sensível. Manter identificadores privados, configuração concreta e detalhes de acesso em documentação privada aprovada pelo operador. Não guardar token, senha, URL com segredo, chave R2, caminho privado ou variáveis de ambiente no Git público.

## Contrato de consulta desejado (não é lista de ferramentas descobertas)

| Operação solicitada | Finalidade |
| --- | --- |
| list_models | Modelos, versões, checkpoints |
| get_training_status | Treinamentos ativos e estado |
| get_training_history | Histórico por execução |
| get_training_metrics | Loss por época, validação, baselines |
| get_model_metadata | Arquitetura, parâmetros, tamanho, hashes |
| compare_checkpoints | Comparação de execuções equivalentes |
| get_render_preview | PNG realmente gerado, vinculado ao checkpoint |
| get_dataset_statistics | Amostras, famílias, categorias, splits |
| get_backup_status | Integridade de backup R2, sem credenciais |
| get_latest_training_report | Último relatório consolidado |
| get_system_resources | CPU, RAM e disco durante treino |

Usar filtros por modelo, checkpoint, categoria, versão e período quando realmente disponíveis. O nome e esquema de cada ferramenta devem ser conferidos no servidor conectado. Não presumir que esta tabela seja implementação ou permissão concedida. O MCP de observabilidade é somente leitura; geração, treino, deploy, cancelamento e promoção não são autorizados por uma consulta. A API local do painel tem ações explícitas distintas e autenticação própria; não expor essas ações pelo MCP de leitura. Não conceder terminal arbitrário, shell, acesso a credenciais ou download de pesos. Exigir autenticação e HTTPS quando remoto, preservar as permissões já existentes e a separação de treino/validação/teste. Pesos ficam na VPS e nos backups R2; não copiar para o Git.

## Registro de homologação futura

Ao confirmar com o Dot, registrar de forma não sensível: data, identificação lógica do serviço, versão/contrato, transporte, operações efetivamente descobertas, consulta externa realizada, origem do relatório/preview, estado da publicação privada e limitações. Endereço de acesso e configuração privada permanecem no local aprovado pelo operador. Até lá: MCP instalado segundo o proprietário; leitura privada pelo GitHub verificada; MCP remoto ainda não verificado por esta sessão.

## Geração por GitHub Actions

O canal de pedidos tipados [ASSET_REQUESTS.md](ASSET_REQUESTS.md) é separado do MCP de leitura. Um JSON novo autorizado aciona render público sem despacho manual; VPS condicionada a runner e ambiente aprovados. Não presume acesso aos pesos nem substitui o runtime protegido.
