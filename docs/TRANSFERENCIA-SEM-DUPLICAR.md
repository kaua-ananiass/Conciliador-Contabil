# Transferência de lançamentos entre computadores

As exportações `.conciliador` agora preservam uma identificação permanente de cada partida e parcela. Exportar Goiandira inclui as contrapartidas vinculadas de Cumari; importar posteriormente o mês de Cumari reutiliza essas mesmas partidas. A ordem inversa também funciona.

A importação informa quantas partidas foram adicionadas e quantas já existiam e foram preservadas. Conferência, comentários e revisões locais permanecem no destino. Exportar novamente o mês, exportar o ano ou reexportar por outro computador não cria outra identidade para a mesma partida.

Se o mesmo pagamento tiver contas, valores, vínculo ou composição diferentes, a operação inteira é cancelada para conferência, sem gravar parcialmente nem sobrescrever a versão local. Pagamentos excluídos não são recriados automaticamente. Dois pagamentos independentes com fornecedor, número e valor iguais continuam distintos.

Arquivos anteriores continuam aceitos. Quando conservam o identificador do pagamento e seu vínculo recíproco, esses dados permitem reconhecer a contrapartida existente. Se um registro antigo não tiver identificação suficiente, o programa solicita conferência/reexportação em vez de supor que pagamentos semelhantes são iguais.

Use a versão corrigida nos dois computadores e gere novamente os arquivos de exportação para obter as identificações permanentes. Não houve limpeza automática de duplicações já gravadas anteriormente nas bases operacionais.

## Todos os parcelamentos da empresa

Em **Exportar → Arquivo do Conciliador → Todos os meses**, a opção **Incluir todos os parcelamentos da empresa** fica marcada por padrão e pode ser desmarcada. Ela inclui todos os parcelamentos cadastrados da empresa selecionada, em todos os seus planos, com valores, número/total de parcelas, datas de pagamento existentes, previsões cadastradas, observações e metadados. Também inclui os pagamentos já registrados vinculados a essas parcelas, seus meses/planilhas e as dependências entre empresas. Não inclui parcelamentos sem relação de outras empresas.

Parcelamentos ainda sem lançamento também são levados, sem gerar pagamentos futuros. Se a opção estiver desligada, continuam sendo exportados os cronogramas completos dos parcelamentos vinculados aos pagamentos selecionados, como antes. Excel, mês isolado e ano não ativam a inclusão geral de parcelamentos.

A importação identifica parcelas já cadastradas por identidade permanente ou pela chave da empresa/plano, nota, fornecedor, emissão e número da parcela. Assim, uma planilha importada anteriormente não duplica o cronograma. Reimportar a planilha preserva a identidade e as previsões existentes. Dados financeiros ou datas conflitantes interrompem a operação inteira para conferência. A prévia informa o total de parcelas; a conclusão distingue parcelas adicionadas e já existentes.

Validação: 84 testes de transferência, pagamentos, vínculos entre empresas e visibilidade da exportação; compilação TypeScript/Vite aprovada. Os cenários usam bases temporárias e dados fictícios.


## Parcelas com identificação antiga repetida

A identificação portátil da parcela é conferida junto com nota, fornecedor, emissão e número da parcela. Cópias equivalentes existentes são reutilizadas, priorizando o vínculo do pagamento já identificado. A importação não apaga cópias antigas nem cria novas. Valores divergentes e vínculos incompatíveis continuam bloqueados, com rollback integral.

Verificado com 50 testes de transferência e teste adicional de cópia antiga equivalente, em dados fictícios temporários.


## Versões excluídas de pagamentos antigos

A busca legada por identificador da solicitação distingue pagamentos ativos de versões excluídas. A restauração seleciona um grupo completo equivalente ao arquivo, conferindo todas as contas, valores, datas, documentos e vínculos de cada partida. As outras versões excluídas permanecem excluídas. A mesma resolução cobre cópias com identificação portátil repetida.
