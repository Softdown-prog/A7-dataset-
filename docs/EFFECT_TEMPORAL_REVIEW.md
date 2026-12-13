# Consolidação temporal — auditoria V1

A auditoria manual A7_EFFECT_TEMPORAL_REVIEW_V1 não aprova arte, treino nem runtime. Reutiliza os renderizadores existentes (isolado Pillow ou composição Graphics Core/Skia CPU), sem reamostrar, sem alterar pixels ou parâmetros e sem persistir prévias. A exportação isolada agora valida a topologia de todos os quadros amostrados e dos endpoints antes de renderizar; para loops, exige igualdade exata das cenas em t=0 e t=1. Não garante suavidade da passagem do último quadro exibido para o primeiro.

```sh
python -m a7_dataset.effect_review --family water
python -m a7_dataset.effect_review --family fire --composite
python -m a7_dataset.effect_review --clip clip.json
```

JSON em stdout. Para clip composto, usar --composite. Reporta IDs estáveis, quadros únicos por hash de pixels premultiplicados em inteiro (RGB oculto sob alpha zero não conta), quadros vazios, repetidos, contato com bordas, bbox semiaberta e massa de alpha em pixels equivalentes opacos. Delta visual: média absoluta de quatro canais sRGB premultiplicados, normalizada por 65025, somente na união de pixels com alpha > 0. É uma métrica diagnóstica, não perceptual nem radiométrica. Registra deltas adjacentes e o salto final→inicial apenas em loops; razão pela mediana adjacente é null quando a mediana é zero. Contato com bordas pode ser intencional; quadros repetidos também. Nenhum limiar artístico automático. Em composição analisa effects, composite, effect_emissive, visible_effect_emissive e base_relit separadamente.

Mede tempo de preparação, tempos de geração de quadros, bytes PNG por canal e tempo total, no ambiente que executa a auditoria. Não mede pico de RSS, nem tempo de rede/browser. Conserva apenas primeiro/anterior e temporários por canal, sem carregar todas as imagens simultaneamente. Não são resultados da VPS por padrão.

## Evidência desta revisão

Módulo effect_quality.py testado isoladamente em NumPy 2.3.5: 16 verificações sintéticas (quatro cenários × 32,96,256,512 px). Casos: RGB invisível não altera identidade; salto deliberadamente abrupto detectado numericamente; quadros vazios e borda detectados, sem seam em não-loop; dimensões divergentes rejeitadas. Git blob SHA-1 do módulo local: c4baa9ec30da39f3edd8ef2d461cf6ef5e04e06b. Sem clone completo (DNS indisponível) e sem Skia/Flask. Os novos testes integrados e auditoria dos presets reais não foram executados nesta sessão. Homologação visual e benchmarks VPS pendentes. Sem CI, treinamento ou deploy.
