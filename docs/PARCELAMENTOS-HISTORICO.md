# Histórico de parcelamentos

A aba **Parcelamentos** mostra os grupos da empresa e do plano atuais em todas as competências, independentemente do mês selecionado em Lançamentos. O mesmo histórico está disponível em **Criar parcelamento → Parcelamentos anteriores**.

- Cards com uma cor estável por grupo, nota, fornecedor, total da nota quando disponível, último pagamento e quantidade de parcelas com/sem pagamento identificado.
- Pesquisa por nota ou fornecedor e paginação de 12 grupos.
- Ao abrir, mostra todas as parcelas, previsões separadas dos pagamentos, datas reais, competência, planilha e conta pagadora. **Abrir pagamento** usa o editor existente e preserva sua confirmação de rascunhos não salvos.
- Parcelas disponíveis de um contrato cadastrado podem ser escolhidas no modal quando nota, fornecedor e emissão correspondem à nota atual. O vínculo só é gravado ao salvar o pagamento.

## Fontes e limites

**Cadastrado:** parcelas locais criadas no Studio ou importadas pelo editor anterior. Pagamentos vinculados contam uma única vez, inclusive múltiplos. Datas de pagamento importadas são mantidas como fonte; previsões não são pagamentos.

**Detectado no histórico:** lançamentos locais ainda sem vínculo que contenham indicação explícita como “Parcela 3/3”, “Parcelamento 3/3” ou documento “123-3/3”. O grupo é uma sugestão, identificado visualmente como tal. Parcelas ausentes ficam como **sem registro identificado**; não se presume que foram pagas nem que estão em atraso. Não são criados vínculos automáticos. Números de notas repetidos e descrições incorretas podem exigir conferência dos pagamentos individuais.

Notas fiscais não informam, por si só, todos os pagamentos anteriores. Registros que não foram importados/salvos localmente ou que não indiquem parcelamento não são inferidos como pagamentos. Nenhum registro financeiro é criado ou alterado pela consulta.

## Parcela atual

Se o comprovante for da terceira parcela, informe **3 em Parcela atual**. A previsão passa a incluir os meses anteriores sem marcar essas parcelas como pagas. Confira o histórico antes de criar outro contrato para a mesma nota.

## Validação

- `tests/test_installment_history.py`: todas as competências, deduplicação de múltiplos, centavos, previsões antigas sem pagamentos presumidos, detecção de histórico, datas importadas, paginação, escopo e fornecedor.
- `tests/test_studio_installments.py`: criação, vinculação e edição preservadas.
- `studio/check-installment-history.mjs`: navegação, cores, detalhes, pesquisa, histórico no modal e escolha da parcela atual sem gravação.
- `studio/check-installments.mjs`: fluxo original de criação e salvamento preservado.

Testes usam apenas dados fictícios e bases temporárias.
