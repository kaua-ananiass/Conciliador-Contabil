# Transferência de lançamentos entre computadores

As exportações `.conciliador` agora preservam uma identificação permanente de cada partida e parcela. Exportar Goiandira inclui as contrapartidas vinculadas de Cumari; importar posteriormente o mês de Cumari reutiliza essas mesmas partidas. A ordem inversa também funciona.

A importação informa quantas partidas foram adicionadas e quantas já existiam e foram preservadas. Conferência, comentários e revisões locais permanecem no destino. Exportar novamente o mês, exportar o ano ou reexportar por outro computador não cria outra identidade para a mesma partida.

Se o mesmo pagamento tiver contas, valores, vínculo ou composição diferentes, a operação inteira é cancelada para conferência, sem gravar parcialmente nem sobrescrever a versão local. Pagamentos excluídos não são recriados automaticamente. Dois pagamentos independentes com fornecedor, número e valor iguais continuam distintos.

Arquivos anteriores continuam aceitos. Quando conservam o identificador do pagamento e seu vínculo recíproco, esses dados permitem reconhecer a contrapartida existente. Se um registro antigo não tiver identificação suficiente, o programa solicita conferência/reexportação em vez de supor que pagamentos semelhantes são iguais.

Use a versão corrigida nos dois computadores e gere novamente os arquivos de exportação para obter as identificações permanentes. Não houve limpeza automática de duplicações já gravadas anteriormente nas bases operacionais.

Validação: 84 testes de transferência, pagamentos, vínculos entre empresas e visibilidade da exportação; compilação TypeScript/Vite aprovada. Os cenários usam bases temporárias e dados fictícios.
