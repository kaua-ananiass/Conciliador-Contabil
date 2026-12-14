# Alterar pagamentos existentes com a Contia

Na aba **Contia**, peça a correção informando empresa, competência, planilha e a alteração desejada. A empresa e o plano são os selecionados no programa. A Contia consulta os pagamentos locais completos, incluindo grupos antigos e múltiplas notas, e prepara uma proposta antes/depois. Nenhum pagamento é modificado durante a consulta ou preparação.

Exemplo:

> Na planilha Baixa de Notas - 11/2026, procure todos os pagamentos da conta Banco do Brasil – 0001-X – Posto Empresa Beta cujo crédito seja 297. Prepare a substituição do crédito 297 por 786, mantendo os débitos, valores e demais campos. Não crie pagamentos. Preserve os que já estão corretos.

Confira a lista e clique em **Aplicar alterações**. O programa valida as revisões dos registros e os totais, aplica o lote em uma transação e mantém os IDs dos pagamentos e partidas existentes. Repetir o clique não duplica a alteração. Se houver alteração concorrente ou erro em um item, o lote inteiro é desfeito.

## Operações

- `consultar_pagamentos`: leitura por ID, competência, nome exato de planilha, conta pagadora exata, fornecedor, documento e conta/lado contábil. Paginação de 100 resultados; dados da empresa/plano atuais, sem conexão remota necessária.
- Proposta `payment_update`: de 1 a 100 IDs, com troca de conta em partidas específicas de débito/crédito ou alteração de campos do pagamento. Uma proposta pode editar as partidas completas de um único pagamento, respeitando os totais.
- São preservados campos não solicitados, detalhes das partidas, notas e vínculo de parcelamento compatível. Alterar documento remove a referência às notas anteriores.
- Vínculos entre empresas devem ser revisados no formulário, para conferir a contrapartida na outra empresa. Eles não são removidos ou contornados pela Contia.
- Não há exclusão em lote nem alteração no banco remoto do Alterdata. A tela de Regras continua restrita à configuração de regras; alterações de pagamentos são preparadas no chat principal.

As instruções e as definições de ferramentas do assistente são compiladas no aplicativo Tauri. Reinicie o desenvolvimento com `npm run tauri:dev` para recompilar a integração Rust.

## Verificação

`.venv\Scripts\python.exe -m unittest tests.test_guia_payment_updates tests.test_guia_queries tests.test_guia`

Os testes usam dados fictícios: 12 pagamentos divergentes e um já correto, conferindo IDs, débitos, valores, documentos, isolamento da empresa, bloqueio de revisões antigas, reversão de falha e idempotência. Nenhum pagamento real foi corrigido por esses testes.
