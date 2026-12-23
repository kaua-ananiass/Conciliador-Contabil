# Abrir um lançamento em outro computador

Use a mesma versão atualizada do Conciliador nos dois computadores.

1. Na lista da origem, clique em **Exportar**. Escolha **Arquivo do Conciliador**
   e o período: **Um mês**, **Um ano** ou **Todos os lançamentos** da empresa e
   do plano selecionados. Para apenas um pagamento, use o download da linha.
2. Salve o arquivo com extensão **.conciliador** e leve-o ao outro computador.
3. No destino, abra **Lançamentos → Importar lançamento**.
4. Confira empresas, quantidade de pagamentos e partidas, período e contas.
   Confirme a importação. Um arquivo com vários pagamentos abre a listagem.

Na mesma janela **Exportar**, escolha **Planilha Excel** para gerar um `.xlsx`
mensal, anual ou de todos os meses. O Excel serve para consulta e intercâmbio;
para levar os vínculos e reabrir no programa, use o `.conciliador`.

O arquivo contém o pagamento completo: códigos e descrições das contas do
plano, débitos e créditos, valores, datas, fornecedor, banco cadastrado usado,
histórico, comentário interno, conferência e dados fiscais das notas vinculadas.
Também acompanha o cronograma de parcelas. Previsões não se tornam pagamentos.
Pagamentos entre empresas incluem as contrapartidas necessárias e seus planos.

A base de destino pode estar vazia. Empresas e planos necessários são criados;
cadastros compatíveis podem ser reutilizados. IDs internos são remapeados para
preservar os vínculos sem depender dos números usados no computador de origem.

Uma conta com o mesmo código mas cadastro diferente interrompe a importação.
Nada é importado parcialmente e nenhum lançamento existente é substituído.
Importar o mesmo arquivo novamente é bloqueado para evitar duplicação.
Arquivos exportados separadamente são pacotes independentes.

Não acompanha regras gerais da empresa, histórico completo de outros pagamentos,
anexos originais, credenciais de banco ou login da Contia. O arquivo contém dados
financeiros e deve ser enviado apenas à pessoa que receberá o lançamento.

O formato é JSON versionado, limitado a 100 MB e 100 mil partidas. Arquivos
individuais da versão anterior continuam aceitos. Não contém comandos nem programas.
A importação fica registrada na auditoria do computador de destino.
