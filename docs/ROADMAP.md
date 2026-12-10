# Roadmap

- V0.1: primitivas com relevo, receitas JSONL, geração em lote, hashes, splits por fórmula e testes.
- V0.2 (parcial): máscaras e mapas de profundidade/normais opcionais e perfil de dez fórmulas implementados. Auditoria global de duplicatas exatas, assinaturas visuais aproximadas e folha de revisão implementadas. Pendentes: revisão artística, homologação VPS, benchmark, mais diversidade e calibrar similaridade perceptual.
- V0.3 (piloto): cinco materiais originais, albedo procedural, brilho por material, luz direcional, auditoria e revisão por material. Pendentes: homologação visual, calibração e benchmark na VPS.
- V0.4 (piloto): seis templates compostos, hierarquia, contato por sobreposição, materiais, mapas de partes visíveis. V0.4.1 acrescenta duas variantes por categoria e contatos por pixel. Pendentes: diversidade maior, soquetes locais/articulações, revisão visual, comparação com o renderer A7.
- V0.5 (parcial): exportador supervisionado texto/atributos → receita, com verificação de origem e arquivos por split. V0.5.1: comandos reversíveis e baseline de recuperação com métricas de render e abstenção OOD. V0.5.2: tokenização tipada reversível, canal numérico e exportação isolada por split. V0.5.3: benchmark paramétrico por grupos de seed em categorias conhecidas, sem reutilizar famílias OOD. V0.5.4: normalização de 11 campos e decoder restrito de primitivas, exportação por split. Pendentes: treinador PyTorch de primitivas, gramática para composições, avaliação estrutural independente, conversor de contratos e homologação.
- V0.6: personagens, articulações, animação e quatro direções reais; revisão visual e avaliação inédita por famílias.

Não expandir por contagem bruta: medir diversidade de fórmulas, qualidade e transferência para assets reais. Não usar teste para ajustar parâmetros; congelar um conjunto independente antes de avaliação final.
