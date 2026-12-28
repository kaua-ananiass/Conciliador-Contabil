# Relatórios de pagamentos

A aba Relatórios utiliza a empresa e o plano selecionados. O gráfico pode mostrar o total por fornecedor ou por data de pagamento. Ao passar o mouse ou focar a barra com Tab, o tooltip mostra nome/data, valor e quantidade. Clicar filtra o detalhamento abaixo; Ver todos remove a seleção. Cada linha possui botão para abrir o lançamento existente.

Os filtros de data inicial/final e busca por fornecedor, documento ou banco são aplicados no backend e também na exportação. Totais consideram apenas a raiz de cada pagamento múltiplo, evitando somar novamente débito, crédito e juros. Os resultados exibem dados locais da empresa selecionada, incluindo contrapartidas que efetivamente pertencem a essa empresa. Não consolide o total de duas empresas como se representasse dois pagamentos financeiros independentes.

Exportar relatório gera um arquivo HTML independente, com totalizadores, barras por fornecedor, resumo e tabela completa. Abra no navegador e use Imprimir para imprimir ou salvar como PDF. O HTML não contém scripts ou conexões externas e os dados textuais são escapados. A exportação preserva os registros do banco. A planilha Excel continua disponível na aba Lançamentos.

Verificação: totais de pagamentos múltiplos, filtros e datas inválidas, HTML escapado e somente leitura, caminhos protegidos. Teste de navegador: tooltip, clique por fornecedor/data, retorno a todos, abertura de pagamento e janela menor.
