# Débito e crédito na mesma linha do Excel

Na exportação Excel, um grupo formado por duas partidas complementares passa a ocupar uma única linha quando:

- Há exatamente um débito e um crédito, com o mesmo valor positivo.
- As partidas pertencem à mesma empresa, plano, planilha, competência e grupo.
- Data, fornecedor, documento, descrição, histórico e conta pagadora são iguais.
- A configuração de histórico automático/fórmula também é compatível.

Exemplo fictício: duas partidas de R$ 30.050,40, uma com débito 81 e outra com crédito 131, viram uma linha de R$ 30.050,40 com ambas as contas preenchidas.

As partidas continuam separadas no banco local e no arquivo `.conciliador`, preservando edição, parcelas e vínculos. A união é apenas uma apresentação na planilha Excel. O relatório `.conferencia.json` distingue `rows` (linhas geradas) e `source_parts` (partidas salvas selecionadas).

Grupos com várias contas, valores diferentes, dados diferentes ou pendências não são unidos automaticamente. Lançamentos independentes não são unidos apenas por coincidência de nota, fornecedor ou valor. As cores, os códigos como texto, as fórmulas de histórico e a formatação do modelo permanecem na saída.
