# Composição de cajados por descrição (piloto)

O Dataset Forge já tem um compositor de camadas usado pelo Flask.
`a7_dataset.staff_composer` converte uma descrição curta em uma receita
`A7_FOUNDATION_COMPOSITION_V1` e chama o **mesmo renderizador**; não instala
outra ferramenta ou servidor. É um baseline determinístico, não inferência.

```sh
python -m a7_dataset.staff_composer \
  'Desenhe um cajado novo de madeira escura, com uma coroa vazada em meia-lua e um cristal azul suspenso.' \
  --output ./preview-cajado-lunar
```

O diretório novo contém `recipe.json` (editável), `staff.png` (RGBA) e
`report.json` (hashes e status de revisão). O componente pode enviar a
receita diretamente à prévia de composição autenticada existente, quando
essa versão estiver disponível. Não publica arte, não abre o holdout e
não carrega pesos.

## Recorte

- Pedido em português com vocabulário controlado e três escolhas
  explícitas: madeira clara/escura, coroa em meia-lua/anel/forquilha,
  cristal azul/verde/roxo. Entrada incompleta, ambígua ou fora do
  vocabulário é recusada; a ferramenta não finge interpretar texto livre.
- Haste, encaixes, coroa e cristal são camadas próprias. O vão é
  uma diferença geométrica, não um preenchimento com a cor do fundo.
- Os três campos resultam em 18 combinações. Gerar as combinações não
  equivale a aprender, e as mesmas combinações não servem como prova
  independente de generalização.

Para uma futura etapa aprendida, separe descrição/atributos e receita-alvo.
Compare o futuro operador com este baseline usando pedidos inéditos e
avalie a receita renderizada tanto estrutural quanto visualmente. O
classificador do ornamento de haste não conhece as camadas do cristal
suspenso e não é reaproveitado automaticamente.
