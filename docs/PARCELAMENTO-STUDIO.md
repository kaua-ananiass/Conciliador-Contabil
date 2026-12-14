# Parcelamento de notas no Studio

Selecione uma nota na etapa **Número do documento**, pelo Enter ou clicando no resultado. A opção **Criar parcelamento** aparece nessa etapa e em **Valor pago**. Se o valor pago for menor que a nota, o editor indica um possível pagamento parcelado.

Na janela de parcelamento, informe a quantidade, qual é a parcela atual, seu valor e a data de referência. Confira os cards mensais e ajuste as datas previstas, se necessário. O valor da parcela atual é preservado; o saldo e os centavos são ajustados na última outra parcela, reutilizando o cálculo da versão anterior. A soma precisa coincidir com o total da nota, e todas as parcelas precisam ter valor positivo.

**Aplicar parcelamento** prepara o formulário: valor pago, partidas simples, descrição e destaque em violeta. Na classificação contábil, **Revisar parcelas** permite conferir a configuração; **Desvincular** remove o vínculo do formulário. O cadastro e o vínculo são persistidos somente em **Salvar lançamento**, na mesma transação do pagamento.

As demais parcelas são referências previstas, sem lançamentos futuros ou pagamentos presumidos. As datas previstas ficam separadas das datas de pagamentos efetivamente registrados. A listagem identifica o lançamento como parcelado. Reabrir o pagamento preserva o vínculo. Parcelas cadastradas anteriormente são apresentadas para seleção, e parcelas vinculadas a outro pagamento não podem ser usadas novamente.

## Regras verificadas

- Nota individual não cancelada, com origem fiscal identificada e empresa correspondente.
- De 2 a 360 parcelas; parcela atual dentro da quantidade; valores inteiros em centavos.
- Datas válidas e ajuste de fim de mês (31/01 → 28/02 → 31/03).
- Documento e valor pago compatíveis com a parcela escolhida.
- Duplicidade de contrato e de vínculo impedida pelas regras existentes.
- Falha ao salvar desfaz tanto o pagamento quanto o novo cadastro de parcelas.
- Vínculos antigos permanecem visíveis no editor novo.

## Verificação

Na raiz: `.venv\Scripts\python.exe -m unittest tests.test_studio_installments tests.test_fiscal_installments`.

Em `studio`: `node check-installments.mjs` e `npm run build`.
