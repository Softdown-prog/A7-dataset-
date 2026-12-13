# Roadmap

- V0.1: primitivas com relevo, receitas JSONL, geração em lote, hashes, splits por fórmula e testes.
- V0.2 (parcial): máscaras e mapas de profundidade/normais opcionais e perfil de dez fórmulas implementados. Auditoria global de duplicatas exatas, assinaturas visuais aproximadas e folha de revisão implementadas. Pendentes: revisão artística, homologação VPS, benchmark, mais diversidade e calibrar similaridade perceptual.
- V0.3 (piloto): cinco materiais originais, albedo procedural, brilho por material, luz direcional, auditoria e revisão por material. Pendentes: homologação visual, calibração e benchmark na VPS.
- V0.4 (piloto): seis templates compostos, hierarquia, contato por sobreposição, materiais, mapas de partes visíveis. V0.4.1 acrescenta duas variantes por categoria e contatos por pixel. Pendentes: diversidade maior, soquetes locais/articulações, revisão visual, comparação com o renderer A7.
- V0.5 (parcial): exportador supervisionado texto/atributos → receita, com verificação de origem e arquivos por split. V0.5.1: comandos reversíveis e baseline de recuperação com métricas de render e abstenção OOD. V0.5.2: tokenização tipada reversível, canal numérico e exportação isolada por split. V0.5.3: benchmark paramétrico por grupos de seed em categorias conhecidas, sem reutilizar famílias OOD. V0.5.4: normalização de 11 campos e decoder restrito de primitivas, exportação por split. V0.5.5: treinador opcional MLP PyTorch de primitivas, avaliação de validação sem fallback e relatório comparativo. V0.5.6: inferência NumPy, carregamento validado e contrato de candidatos para integração futura. V0.5.7: grafo supervisionado de objetos V2, decoder estrito e treinador multi-cabeça independente. V0.5.8: inferência NumPy de objetos, políticas raw/topologia e métricas de partes, arestas e contatos. V0.5.9: perfil de diversidade geométrica com layouts de partes opcionais, transformações originais e auditoria estrutural. Pendentes: execução piloto em corpus revisado, homologação, gramática para composições, avaliação estrutural independente e conversor de contratos.
- V0.6.0: gerador frontal de anatomia, 16 partes, 15 contatos e dataset independente por famílias de proporção. V0.6.1: rig local, cinemática direta e exportação verificada por split. V0.6.2: regressão neural de esqueleto e avaliação por famílias de proporção, com baselines. Pendentes: inferência de rig, aparência, quatro direções reais, revisão visual e avaliação inédita por famílias.

Não expandir por contagem bruta: medir diversidade de fórmulas, qualidade e transferência para assets reais. Não usar teste para ajustar parâmetros; congelar um conjunto independente antes de avaliação final.

- V0.6.3: gerenciador central CLI, geração e treino explícitos e separados, catálogo persistente com identidade dos dados e pesos. Pendentes: fila/histórico de operações, API/painel local, homologação na VPS e importação de acervos anteriores.

- V0.6.4: workflows manuais independentes para geração, treinamento e consulta ao catálogo no runner VPS existente. Pendentes: homologar runner/volume efetivos, histórico de falhas, fila e painel próprio.

- V0.6.5: fila SQLite local com execução explícita, progresso por amostra/época, estados persistentes, cancelamento de pendentes e recuperação manual de interrupções. Pendentes: API/painel, ligação opcional aos workflows e homologação VPS.

- V0.6.6: API local autenticada e painel web inicial com presets, prévia real, edição de parâmetros, fila e catálogo. Pendentes: editor por arraste, biblioteca de receitas autorais/variações, acesso de agentes e implantação VPS.

- V0.6.7: inferência NumPy canônica de anatomia, integridade de pesos e teste de paridade com checkpoint sintético treinado. Pendentes: migrar adaptador Asset Forge após CI/paridade, homologar pesos VPS e ampliar corpus de aparência/vistas.

- V0.6.8: corpus frontal de aparência com patches de roupas e equipamento simples local, máscaras e divisão por famílias de proporção; contratos de autoria do Asset Forge V5.1/V5.3. Pendentes: exportação/treinador de aparência, integração gerenciador/painel, paridade raster e corpus multidirecional.

- V0.6.9: exportação verificada por split e quarto piloto neural (aparência), baseline por estilo e métricas de raster condicionadas ao corpo fornecido. Pendentes: inferência NumPy, gerenciador/painel, paridade Asset Forge e corpus de vistas.

- V0.7.0: quarto modelo integrado ao gerenciador, fila, painel e workflow manual; inferência NumPy e prévia de traje condicionada ao corpo explícito. Pendentes: paridade raster Asset Forge, migração do adaptador anatômico, corpus multidirecional, biblioteca de receitas autorais e homologação VPS.

- V0.7.1: migração do painel para Flask/Jinja2 por decisão do proprietário; API v1, fila SQLite e dados mantidos. Templates separados e testes de relocação/prefixo. Corpus de quatro direções continua próximo, sem mudança de infraestrutura.

- V0.7.2: corpus agrupado de quatro vistas a partir de jobs autorais explícitos, executor Asset Forge fixado, validação de identidade/recebimento raster e isolamento de splits. Pendentes: gerador automático de projeções genuínas, homologação visual real, exportador/treinador multidirecional e painel.

- V0.7.3: propostas automáticas de quatro direções com identidade comum, projeção de volumes analíticos, validação raster local e diagnóstico de cobertura. Pendente: medir aceitação/qualidade, paridade ponta a ponta, equipamentos, painel e quinto treinador.

- V0.7.4: revisão de quatro direções no painel Flask, diagnóstico de oclusão/contatos e benchmark sintético com evidência no CI. Pendente: analisar cobertura real e introduzir compositor/perfil de oclusão versionado, homologar Asset Forge e treinar quinto modelo.

- Continuidade operacional: [MCP.md](MCP.md) registra instalação informada do MCP, descoberta e homologação remota pendentes nesta sessão, e fallback privado de evidências verificado. Sem mudança de código ou versão.

- V0.7.5: superfícies orgânicas parametrizadas (pedra/folha), mapas de materiais/albedo, corpus por família e revisão real em CI. Próximos: cascas/raízes, composições hierárquicas de folhagem, integração de contratos e treino após avaliação visual. Benchmark direcional anterior 15/15 válido estruturalmente, não aprovação artística.

- V0.7.6: perfil separado wood-v1, casca, anéis, curvas e raízes com mapas supervisionados e prévias RGBA individuais de treino. Próximos: composição hierárquica de folhagem, refinamento pedra/musgo, comparação artística e integração dos contratos. Sem alteração de surface-v1.

- V0.7.7: perfil foliage-v1, hierarquia raiz/ramo/folha, sobreposição analítica, mapa de partes e materiais; auditoria estendida a madeira e folhagem. Próximo: refinamento pedra/musgo, revisão visual e exportação para treinador orgânico; integração painel/Asset Forge pendente.

- V0.7.8: rock-v1, micro-relevo multiescala, fissuras/estratos e mistura contínua de materiais com mapa supervisionado; CI e auditoria. Próximo: exportador orgânico verificado e piloto PyTorch com baseline e avaliação por família. Frente restrita ao Dataset Forge.

- V0.7.9: exportação supervisionada portátil para quatro perfis, com reconstituição determinística, mapas verificados e separação de leitura por split. Treinadores são frente externa; próximo: corpus de validação intra-domínio independente por seeds, ampliar famílias de terrenos e composições originais, revisão visual.

- V0.8.0: corpus orgânico intra-domínio, grupos de seed disjuntos, geração balanceada e verificação por split. surface-v1 separado do recorte especializado. Próximo: terrenos e texturas contínuas; montador local de releases do catálogo unificado conforme UNIFIED_DATASET.md. Treinadores externos inalterados.

- V0.8.1: pausa na expansão de famílias por solicitação do proprietário; revisão visual de 18 PNGs de treino, seis hashes históricos, candidatos wood-v2/foliage-v2 e matriz train-only abrangendo primitivas/objetos/materiais/anatomia/orgânicos. Próximo: inspecionar renders V2, refinar famílias restantes e critérios de revisão visual, depois retomar terrenos e catálogo unificado. Sem promoção ou treino.

- V0.8.2: revisão real da matriz anterior, 11 sentinelas de primitivas/materiais e acabamento candidato separado (sem mudança de suporte). Próximos: conferir pares reais, revisão de objetos/anatomia e rochas, cobertura/antialias versionados quando justificados. Expansão continua pausada.

- V0.8.3: revisão visual de 11 pares primitivas e 12 objetos anteriores; acabamento candidato de espada/escudo/árvore/casa por papel e mais 12 sentinelas legadas. Próximo: pares reais, geometria estrutural e anatomia, revisão orgânica. Sem promoção ou treino.

- V0.8.4: revisão dos 12 pares V0.8.3 e candidatos estruturais tree/house com partes conectadas, mapas recalculados, comparação em três seeds. Próximo: conferir pares reais, anatomia, rochas e revisão de cobertura; não expandir famílias até completar avaliação. Treinadores e Asset Forge inalterados.

- V0.8.5: seis pares estruturais V0.8.4 e três humanoides legados inspecionados; acabamento e raios anatômicos candidatos, três hashes adicionais, nove pares com mapas próprios. Próximo: avaliação visual, transições anatômicas e revisão orgânica/rochas. Sem treinamento ou promoção.

- V0.8.6: nove pares anatômicos e matriz orgânica inspecionados; seis pares candidatos rock-v1 com relevo novo, cavidades e blend recalculado. Próximo: inspecionar pares reais, revisão de cobertura e checklist visual; expansão ainda pausada.

- V0.8.7: seis pares reais de rochas conferidos; candidato de cobertura de borda em 13 pares de primitivas/materiais/rochas, fundos claro/escuro, núcleo preservado. Próximo: inspecionar pares, consolidar checklist e cobertura de composições/anatomia com geometria estável. Sem expansão ou treino.

- V0.8.8: prioridade do proprietário para currículo geometry-first. Corpus declarativo sem PNG, 19 famílias padrão, seeds disjuntas, hash da receita completa. Próximo: validar smoke, ampliar representação explícita de curvas orgânicas e construir associação visual por replay; revisão artística anterior continua separada. Nenhum treinador modificado.

- V0.8.9: currículo original de 10 mil exemplos como meta indicativa; lote 001 de mil fundamentos solicitado no GitHub Actions, 10 famílias, 800/200. Próximo: validar artefato e desenvolver transformações. Sem treino ou promoção.

- V0.9.0: lote 001 de 1.000 fundamentos confirmado no Actions 48679292743, três workflows V0.8.9 verdes. Pool de workers de desenvolvimento com catálogo tipado, planos, recibos, índice e execução paralela; homologar primeiro smoke. Depois transformações geométricas. Sem alterar fila VPS/treinador.

- V0.9.1: pool V0.9.0 validado, três CIs verdes. Lote 002 solicitado via worker transforms (1000 relações, 10 operações). Próximo: conferir recibo, interseções e composição de regiões, volume. Sem treino ou promoção.

- V0.9.2: lote 002 confirmado (1000, 800/200, três workflows verdes); lote 003 solicitado via worker relations, 1000 relações e operações de regiões. Próximo: conferir recibos, volume e projeção 2.5D; depois contornos complexos. Sem treino ou promoção.

- V0.9.3: lote 003 confirmado, 3000 exemplos acumulados e três workflows verdes. Lote 004 solicitado via worker volume (1000 sólidos/projeções). Próximo: verificar recibo e composição estrutural com restrições. Sem treino.

- V0.9.4: lote 004 confirmado, 4000 exemplos acumulados, três workflows verdes. Lote 005 solicitado via worker assemblies, dez famílias de objetos compostos. Próximo: confirmar recibos e anatomia articulada/criaturas, depois vegetação e terrenos. Sem treino ou promoção.

- V0.9.5: lote 005 confirmado (5000 acumulados, três workflows verdes); lote 006 solicitado via worker articulation, 1000 lições de esqueletos e cinemática direta. Próximo: verificar recibo, contornos segmentados e restrições de pose, depois vegetação e terrenos. Sem treino ou promoção.

- V0.9.6: lote 006 confirmado (6000 acumulados, três workflows verdes). Lote 007 implementado via worker contours, 1000 exemplos planejados; CI não executado por solicitação do proprietário. Próximo: verificar lote e desenvolver vegetação hierárquica e terrenos. Sem treino/promoção.

- V0.9.7: lote 008 implementado via worker vegetation, 1000 exemplos planejados. Lotes 007/008 aguardam validação e geração; total confirmado 6000. Próximo: rochas e terreno, depois equipamento e construções/composições. Sem CI solicitado, treino ou promoção.

- V0.9.8: lote 009 implementado via worker relief, 1000 exemplos planejados. Lotes 007/008/009 aguardam validação e geração; total confirmado 6000. Próximo: composição avançada e relações de equipamento/construções/ambiente. Sem CI solicitado, treino ou promoção.

- V0.9.9: lote 010 implementado via worker composition. Currículo inicial de 10 mil planejado; 6000 confirmados, 4000 pendentes. Nova meta indicativa 1–3 milhões, marcos 100 mil/500 mil/1 milhão/2–3 milhões, condicionados a diversidade e ganhos. Próximo: planejador de shards, auditoria e execução autorizada; [plano](DATASET_SCALE.md). Sem treino/CI solicitado.

- V0.9.10: lote 011 implementado, união ortogonal de contornos; 11000 planejados, 6000 confirmados. Próximo: offsets, interseções de curvas, cavidades curvas e suavização. Escala de 50–100 milhões é possibilidade investigativa, não autorização de execução; priorizar cobertura e medição. Sem treino/CI solicitado.

- V0.9.11: lote 012 implementado via offsets, expansão e contração ortogonal exatas. Total 12000 planejados, 6000 confirmados; 007–012 sem recibo. Próximo: interseções de curvas, cavidades curvas e suavização. Sem treino/CI solicitado.

- V0.9.12: lote 013 implementado, contatos Bézier racionais em domínio restrito. 13000 planejados, 6000 confirmados. Próximo: cavidades e recortes curvos, suavização. Sem treino/CI solicitado.

- V0.9.13: lote 014 implementado via curved_cutouts, cavidades e recortes curvos de área exata em domínio delimitado. 14000 planejados, 6000 confirmados. Próximo: suavização orgânica, depois cobertura Terrania e shards. Sem treino/CI solicitado.

- V0.9.14: lote 015 implementado via smoothing, suavização seletiva de contornos com checagens racionais. 15000 planejados, 6000 confirmados. Fecha a implementação dos lotes 011–015; próximo: auditoria dos lotes pendentes, cobertura Terrania e shards, sem treino ou CI solicitado.

- Auditoria Terrania V1: 218 registros de fontes selecionadas, 137 bases genéricas e 81 lacunas especializadas; zero identidades homologadas. [Inventário](TERRANIA_COVERAGE.md). Próximo: especializar equipamento (arco, flecha, bordão e roupas) e planejar shards; validar 007–015 antes de geração ampliada. Sem CI/treino.

- V0.9.15: lote 016 implementado via fantasy_bows, onze perfis de ícones de arco e âncoras visuais. 16100 planejados, 6000 confirmados; sem homologação de identidades. Próximo: flechas e acessórios visuais, validação pendente e shards. Sem treino/CI.

- V0.9.16: gerador por blocos V1 e lote 017 (1000 pictogramas planejados). 17100 planejados, 6000 confirmados. Evoluir receitas e ferramenta conjuntamente; próximo validar blocos, benchmark e bordões/roupas. Sem CI/treino.

- V0.9.17: catálogo, geração individual sob demanda, registro de 18 geradores e lote 018 de 1500 exemplos planejados. 18600 planejados, 6000 confirmados. Validação e benchmark pendentes; próximo roupas e composição. Sem CI/treino.

- Graphics Core — melhoria transversal planejada: albedo, normal, depth, emissive e máscaras de materiais/roupas/equipamentos, com passes alinhados e contrato opt-in. [Backlog e estudo de viabilidade](RENDER_PASSES_PLAN.md). Sem implementação, CI, treino ou deploy nesta atualização.

- Render passes: contrato opt-in e adaptador CPU do motor de altura, com albedo, normal, height, emissive zero, cobertura e IDs de partes/materiais. Profundidade de câmera explicitamente ausente; API Flask experimental. [Contrato](RENDER_PASSES_V1.md). Testes adicionados sem execução de CI; volume e integração vetorial pendentes.

- Render passes volumétricos: backend estático opt-in com captura de atributos no z-buffer, profundidade de câmera PNG16, emissão de materiais, normais finais e IDs/grupos de máscaras visíveis. [Contrato](RENDER_PASSES_V1.md). Sem CI, treino ou deploy; validação e integração vetorial/animada pendentes.

- Render passes animados: intervalo de profundidade por clip, captura por pose real em quatro direções, manifesto de alinhamento e exportação incremental CLI; API de prévia de frame. [Contrato](RENDER_PASSES_V1.md). Sem CI/treino/deploy; atlas físico, UI/ZIP e homologação pendentes.

- Graphics Core: contrato opt-in de superfícies vetoriais opacas com pigmento explícito, relevo planar, emissão e máscaras semânticas, API de passes Skia. [Documentação](GRAPHICS_SURFACES.md). Sem CI, treino ou deploy; relevo curvo, UI/ZIP, atlas e homologação pendentes.

- Graphics Core V2: relevo curvo analítico, dobras e ondulações locais por camada, derivadas exatas para normal maps e exemplo de túnica. [Contrato](GRAPHICS_SURFACES.md). V1 preservado, sem CI, treino, deploy ou homologação. Próximo: texturas intrínsecas de materiais e iluminação diagnóstica.

- Graphics Core V3: pigmentos procedurais de tecido, madeira, couro, metal escovado, pedra, cristal e gosma opaca, com albedo independente e receita determinística. [Contrato](GRAPHICS_SURFACES.md). V1/V2 preservados; sem CI, treino, deploy ou homologação. Próximo: iluminação diagnóstica e propriedades de material.

- Graphics Core: iluminação diagnóstica V1 em CPU, combinação dos mapas originais com luz ambiente/direcional/pontual, rugosidade, metalicidade e especular por material. [Contrato](GRAPHICS_LIGHTING.md). Sem CI, treino, deploy ou homologação. Próximo: controles visuais no Flask, exportação e validação.

- Graphics Core: inspetor Flask de superfícies e iluminação, comparação de canais, controles de pigmento/luz/material, download nativo PNG e JSON. [Uso](GRAPHICS_LIGHTING.md). Sem CI, deploy, treino ou homologação. Próximo: exportação ZIP e atlas alinhados, transformação de superfícies e testes de execução.

- Graphics Core: ZIP estático de revisão com mapas nativos, receita, iluminação e inventário SHA256; recusa divergência da prévia. [Contrato](GRAPHICS_BUNDLE.md). Sem CI, treino, deploy ou homologação. Próximo: atlas por canal para animações volumétricas e verificação de execução.

- Render passes animados: atlas físico sincronizado por canal, paginação de 4096 px, preservação de PNG16 e hashes de origem, CLI sem rerender. [Contrato](VOLUME_PASS_ATLAS.md). Sem CI, treino, deploy ou homologação. Próximo: ZIP animado e validação de execução.

- Render passes animados: ZIP de revisão a partir do atlas existente, streaming, rig/clip/receitas, verificação de integridade sem extração e publicação sem sobrescrever. [Contrato](VOLUME_ANIMATION_BUNDLE.md). Sem CI, treino, deploy ou homologação. Próximo: validação de execução, UI animada e transformação de superfícies.

- Consolidação dos render passes: verificador ZIP animado compartilha validação semântica com exportador; testes de metadados contraditórios com hashes recalculados. Render volumétrico reutiliza a amostra intrínseca de material entre beauty e captura, sem mudar a fórmula do shader. Homologação do repositório integral ainda pendente; sem CI, treino ou deploy.

- Consolidação gráfica 2: otimização de textura com detalhe zero e validação de mapas nativos na iluminação; 105 comparações RGBA isoladas iguais, verificações sintéticas de luz e rejeição de formatos/legendas inválidos. [Evidências e limites](GRAPHICS_CONSOLIDATION.md). Suite integral e homologação visual pendentes; sem CI, treino ou deploy.

- Consolidação gráfica 3: verificação semântica compartilhada dos oito mapas vetoriais e lit na prévia e ZIP estático; testes com PNGs reais sintéticos e mutações rehashadas. Preserva alterações paralelas do Drawing Lab. Homologação integral pendente, sem CI, treino ou deploy.

- Consolidação gráfica 4: ponte experimental Drawing Lab/Graphics Core, composição de efeitos RGBA sem duplicar operadores, cobertura separada e recibos de origem. [Contrato](GRAPHICS_EFFECT_COMPOSITION.md). Homologação integral pendente, sem CI, treino ou deploy.

- Graphics Core/Drawing Lab: composição V2 com emissão declarada por camada, mapa RGBA independente, proxies pontuais opcionais e comparação base/relit. Reutiliza shader e render original; sem simulação física, CI, treino, deploy ou homologação. [Contrato](GRAPHICS_EFFECT_COMPOSITION.md).

- Graphics Core/Drawing Lab: composição V3 com ordem por parte visível, cobertura do oclusor e emissão visível, sem inventar profundidade nem rerender da base. [Contrato](GRAPHICS_EFFECT_COMPOSITION.md). Testes adicionados, homologação integral pendente; sem CI, treino ou deploy. Próximo: tempo determinístico e animação dos efeitos.

- Drawing Lab: núcleo temporal V1 para fogo, fumaça, água, gosma e orbe; tracks smoothstep, seed fixa, fase de ondas e sequência PNG/JSON/TS com hashes. [Contrato](DRAWING_EFFECT_ANIMATION.md). Sem CI, treino, deploy ou homologação. Próximo: composição V3 animada e atlas.

- Graphics Core: composição temporal V1 combina cinco famílias de efeitos com emissão/oclusão V3, base estática reutilizada, dez canais por quadro, recibos e exportação em fluxo. [Contrato](GRAPHICS_EFFECT_ANIMATION.md). Testes escritos, homologação pendente; sem CI, treino ou deploy. Próximo: atlas de efeitos sincronizado e prévia visual.

- Graphics Core: atlas de efeitos V1, oito canais variáveis paginados, dois estáticos independentes, preservação de PNG16 e hashes, CLI sem rerender. [Contrato](GRAPHICS_EFFECT_ATLAS.md). Testes escritos, homologação pendente; sem CI, treino ou deploy. Próximo: prévia visual e revisão integrada dos efeitos.

- Graphics Core: inspetor temporal Flask, presets, lotes de quatro quadros, reprodução local sincronizada e comparação de dez canais, downloads de revisão. [Contrato](GRAPHICS_EFFECT_ANIMATION.md). Testes adicionados, homologação Skia/Flask/navegador pendente; sem CI, treino ou deploy. Próximo: consolidação dos efeitos e homologação visual.

- Consolidação temporal 1: preflight de topologia/endpoint no exportador isolado, auditoria de continuidade, cobertura, duplicatas e tempos para efeitos e composição. [Evidência](EFFECT_TEMPORAL_REVIEW.md): 16 verificações numéricas isoladas; presets reais, Skia, Flask e VPS pendentes. Sem CI, treino ou deploy.

- Consolidação temporal 2: render real isolado dos cinco presets (120 quadros antes/depois), defasagem de tracks em quatro famílias e regressão executada localmente. Quadros únicos 40→60, sem vazios/bordas, sem aumento do seam; água idêntica. [Evidências e limites](EFFECT_TEMPORAL_REVIEW.md). Sem CI, treino, deploy ou homologação completa. Próximo: otimizar o custo de rasterização e repetir a revisão da composição integrada quando ambiente permitir.

- Consolidação temporal 3: composição regional de gradientes e reutilização limitada de recortes no Drawing Lab. 140 comparações reais/sintéticas com resposta idêntica, quatro unittest locais OK, microbenchmark local documentado. [Evidências](EFFECT_TEMPORAL_REVIEW.md). Sem CI, treino, deploy ou homologação integral.

- Consolidação temporal 4: tiles regionais para sólidos e contornos, 221 comparações com resposta idêntica, seis unittest locais OK; benchmark esparso e RSS de processo documentados, ganho não universal (70 px mais lento na amostra). [Evidências](EFFECT_TEMPORAL_REVIEW.md). Sem CI, treino, deploy ou homologação integral.

- Consolidação temporal 5: auditoria de integridade dos dez canais V3 no comando manual, 40 composições de referência com efeitos reais, 36 corrupções de PNG e cinco alterações de metadados rejeitadas. Teste Skia integrado pendente. [Evidência](EFFECT_TEMPORAL_REVIEW.md). Sem CI, treino ou deploy. Próximo: movimento orgânico determinístico dos efeitos.

- Movimento orgânico I: clip V2 opcional para fogo e fumaça, onda viajante, brasas e puffs transportados com fade de reciclagem. 48 quadros reais novos, 60 respostas V1 idênticas, quatro unittest locais OK. [Evidências](DRAWING_ORGANIC_MOTION.md). Sem CI, treino, deploy ou homologação integral. Próximo: refinar movimento e sobreposição; água e gosma.
