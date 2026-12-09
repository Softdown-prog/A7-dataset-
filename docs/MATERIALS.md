# V0.3 — aparência procedural original

Cinco modelos analíticos em coordenadas locais rotacionadas do objeto, sem fotos, SVG, modelos externos, ruído baixado ou APIs. Madeira: veios ondulados; metal: microfaixas direcionais e brilho estreito; pedra: variação mineral e veios; couro: granulação; tecido: cruzamento de trama. São aproximações estilizadas e não simulações físicas ou amostras reais.

A opção --materials é aditiva. Cada receita inclui material={version:1,name,phase,frequency,strength}, cor RGB, ambiente, especular e luz. Os parâmetros são determinísticos por seed. O material modula albedo em torno da cor-base e o expoente especular por fórmula fixa da versão 1. A luz mantém o vetor e as normais geométricas; não há bump mapping, sombras projetadas ou reflexão física. Máscara, altura e normal são idênticas às da mesma geometria sem material. As fórmulas antigas continuam disponíveis; qualquer alteração futura nas fórmulas de material exige nova versão.

O material muda a cada bloco completo de famílias; classic requer 25 exemplos, extended 50. A cada ciclo completo, cada par família/material ocorre uma vez. Lotes múltiplos de 50 no extended têm distribuição igual por par; split continua por família, não por material. A auditoria valida parâmetros e contagens, não prova autoria ou fidelidade física. O relatório de revisão por material seleciona as primeiras imagens, não é amostra estatística nem aprovação.

Não misturar lotes de mesma seed sem revisar também a geometria subjacente: a mesma forma pode aparecer com aparência distinta. Nenhum dataset é promovido ao treinamento automaticamente. Falta revisão visual, calibração de frequências para resolução baixa, benchmark VPS e avaliação real de generalização.
