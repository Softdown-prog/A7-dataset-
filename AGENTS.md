# Regras do projeto

**Autoria e uso externo:** consulte a [política de atribuição, autorização e participação comercial](docs/ATTRIBUTION_AND_COMMERCIAL_USE.md). Preserve créditos e licenças de terceiros; não conceda autorização comercial em nome do proprietário nem modifique os termos de licenciamento existentes.

Leia README.md, docs/CONTRACT.md e docs/ROADMAP.md antes de editar.
- Produzir fórmulas e exemplos originais, sem copiar datasets, desenhos ou pesos externos.
- Não confundir geometria de suporte com visual final: preservar profundidade, iluminação e alpha.
- Usar Python CPU; PyTorch pertence ao experimento opcional experiments, não ao gerador. CI neural é smoke sintético; não promover pesos ou iniciar treino de produção automaticamente.
- Cada família de fórmula deve ter identificação, documentação e teste. Variantes da mesma família não atravessam splits oficiais OOD. O experimento separado seed_group_in_domain usa apenas categorias originalmente de treino, com seeds globais disjuntas; não é avaliação estrutural independente.
- Manter lotes reproduzíveis, receitas versionadas, proveniência e hashes. Não versionar outputs massivos.
- Testar com unittest; não afirmar aprovação artística com métricas sintéticas.
- Não promover dados ao Asset Forge, Drive ou VPS automaticamente. Não definir licença comercial sem decisão do proprietário.
- Desenvolvimento e pilotos podem avançar em paralelo. Resultado inicial ruim não bloqueia evolução; preservar métricas, critérios, versões, pesos e conjuntos de teste. Não promover candidatos automaticamente.
- O gerenciador local separa deploy de geração e treino. Não acionar trabalhos de produção em push; não sobrescrever datasets, checkpoints ou registros existentes. Operações explícitas por ID; smoke de CI não é treinamento de produção.
- Priorizar operação simples para proprietário não desenhista e agentes: presets, receitas JSON, prévias reais, validação explícita e API única. Não tornar desenho manual obrigatório nem usar prévias não aprovadas como treinamento.
- Frontend web: Flask + Jinja2, HTML/CSS e JavaScript nativo para interação. Não introduzir Angular/React/Node, ORM ou migração de banco sem decisão explícita. Manter API v1, templates carregados por caminho do pacote, URLs via url_for/SCRIPT_NAME, autoescape e testes de compatibilidade do SQLite.

## Integração MCP e continuidade

- Leia [docs/MCP.md](docs/MCP.md) ao iniciar qualquer nova sessão de trabalho. O proprietário já informou a instalação de um MCP para este repositório. Reaproveitar o serviço existente; descobrir ferramentas do cliente e confirmar a consulta externa autorizada antes de declarar conexão funcional. Não instalar outro MCP nem alterar infraestrutura sem necessidade comprovada e autorização.
- Para evidências reais de treinamento, use o MCP de consulta quando disponível ou o índice privado A7 via GitHub autorizado. Separar leitura real, estado informado, smoke sintético e implantação. Não inventar endpoint, credenciais ou resultados. Atualizar o registro operacional não sensível após mudança verificada.

## Pedidos de assets por GitHub

- Leia [docs/ASSET_REQUESTS.md](docs/ASSET_REQUESTS.md). Só criar pedido novo com autorização explícita; use target github para originais públicos ou vps somente após homologação/ativação pelo operador. Não enviar pesos, dados privados ou comandos arbitrários; não promover arte. Não modificar o workflow manual protegido do runtime existente.

## Escopo de desenvolvimento paralelo

O proprietário definiu em 10/12/2026 que esta frente trabalha somente no Dataset Forge (`A7-dataset-`). A frente Asset Forge é responsabilidade de outro agente; documentar contratos de consumo aqui, sem editar o outro repositório ou perfis de jogos. Não publicar dados ou pesos automaticamente.

Treinadores ficam sob responsabilidade da frente separada indicada pelo proprietário; priorizar geração, contratos, exportação supervisionada e validação de dados nesta frente. Não implementar novo treinador sem solicitação específica.

## Qualidade antes de expandir famílias

Solicitação do proprietário: revisar formas existentes, detalhe, silhuetas, encaixes, materiais e luz antes de criar novos perfis. Usar PNGs reais de famílias de treino; não usar validação/teste reservado para escolher refinamentos. Guardar baseline de raster e versões imutáveis. Mudanças visuais incompatíveis exigem novo contrato, comparação lado a lado e revisão artística explícita. Não tratar aumento de ruído, perda ou CI verde como prova de arte melhor. Não promover candidatos automaticamente.

## Currículo geométrico primeiro

Solicitação do proprietário: preparar primeiro corpus de comandos/receitas geométricas sem imagens, depois associação visual por identidade e split, e só então acabamento. O treinador é responsabilidade da outra frente; não alterar Asset Forge, VPS ou pesos. Não promover candidatos de revisão visual. Preservar hashes e teste oficial. Ver docs/GEOMETRY_FIRST.md.

## Workers de desenvolvimento

Por solicitação do proprietário, consultar workers/README.md ao iniciar tarefas extensas. Usar planos tipados do pool para indexação, geração e auditoria no GitHub Actions; aproveitar recibos e logs em vez de inspeção repetitiva. Não usar shell arbitrário, não confundir worker determinístico com agente IA, não acionar treino/VPS ou promoção por esse pool. Manter fila local existente intacta.
