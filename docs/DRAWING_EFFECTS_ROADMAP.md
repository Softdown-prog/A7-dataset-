# Drawing Lab — planejamento de efeitos e materiais dinâmicos

Estado atual: oito famílias com operadores estáticos experimentais, incluindo orb_static. Próximo marco: auditoria de receitas e renderizações, regressão, desempenho e revisão artística antes de animação. Não implica implantação, homologação, treinamento ou integração com jogo. Catálogo consultável pela API autenticada. Prioridade sugerida: gosma e escorridos após máscaras/recortes; água, fumaça e fogo após transparência variável e controle temporal; efeitos de combate após curvas de trajetória e exportação animada.

| Família | Técnica candidata | Parâmetros a definir | Aceite visual futuro |
|---|---|---|---|
| slime | V1: contorno polar contínuo com lobos e gradiente radial; união implícita ainda futura | viscosidade e tensão estilizadas, lobos, transparência | silhueta contínua, sem bolhas desconectadas involuntárias |
| drip | V1: curvas cúbicas orientadas, pescoço afunilado, gota independente ou aderida | ponto de adesão, comprimento, viscosidade | contato coerente, ponta arredondada, escorrimento natural |
| water | V1: superfície elíptica orientada, faixas onduladas e gradientes de alpha; refração futura | fluxo, amplitude, reflexos, transparência | bordas translúcidas, direção e animação coerentes |
| smoke | V1: elipses com fade radial, meandro determinístico e expansão; advecção futura | densidade, turbulência, vento, dissipação | alpha suave e sem borda de recorte |
| fire | V1: silhueta única com pontas, núcleo recortado e brasas opcionais | temperatura, combustível, subida, turbulência | núcleo claro, contorno variável e continuidade temporal |
| sword_trail | V1: arco circular de largura variável, fade longitudinal aproximado e núcleo luminoso | trajetória, largura, duração, fade | acompanha o arco da espada, sem artefatos |
| projectile | V1: sprite orientada de flecha ou energia, núcleo e rastro opcional; movimento futuro | velocidade, direção, duração, rastro | orientação e âncora consistentes |
| orb | V1: corpo radial, núcleo recortado, filamentos internos e halo opcional limitado | raio, brilho, pulso, cor | volume legível sem halo excessivo |

## Contrato futuro para efeitos dinâmicos (proposta, não aceito pela API)
Receita versionada por família, seed explícita para variações, posição/âncora, parâmetros tipados e, para animação, tempo normalizado e duração. Operador CPU determinístico independente da sessão da IA. Job persistente vinculado à revisão do workspace; somente tipos registrados e validados. Sem scripts arbitrários. Saídas pretendidas: cena editável quando representável, TypeScript procedural, PNG RGBA e quadros de animação com metadados. Para efeitos raster que não puderem ser traduzidos fielmente ao Canvas, declarar a limitação; não substituir silenciosamente por aproximações. Preservar composição, alpha, hashes, seed e revisão. Não exigir simulação física completa.

## Critérios gerais
Comparar render CPU, preview e TS com tolerância explícita; testar limites, determinismo, recuperação e transparência. Medir CPU/RAM e tempo na VPS, revisar amostras estáticas e sequências antes da promoção. Sem dependência de GPU ou serviço externo na primeira implementação. Não misturar rascunhos com corpus aprovado. Os efeitos não devem bloquear o trabalho corrente de anatomia e volumetria.

## Integração com Graphics Core

[Ponte de composição V1](GRAPHICS_EFFECT_COMPOSITION.md) reutiliza os operadores e o preview Drawing Lab para efeitos à frente ou atrás de superfícies Skia, mantendo os mapas opacos separados. Não é conversão de contrato nem simulação física. API experimental, sem animação ou homologação.

A ponte V2 acrescenta emissão explicitamente declarada por camada e proxies pontuais opcionais sobre base iluminada. Preserva pintura/alpha e contratos estáticos. [Contrato e limites](GRAPHICS_EFFECT_COMPOSITION.md#v2--emissão-declarada-e-luz-pontual-opcional). Próximo: oclusão controlada e tempo determinístico.

V3: oclusão artística por parte visível via IDs existentes e alpha nativo; preserva emissão pré-oclusão e exporta contribuição visível. Não é profundidade física. [Contrato](GRAPHICS_EFFECT_COMPOSITION.md). Próximo: sequência temporal determinística.

## Primeiro núcleo temporal

[Animação de efeitos V1](DRAWING_EFFECT_ANIMATION.md) implementa tracks determinísticos para cinco famílias, fase de ondas, prévia por quadro e exportação CLI editável. O contrato dinâmico completo de jobs/atlas/integração permanece futuro. Sem homologação integral.
