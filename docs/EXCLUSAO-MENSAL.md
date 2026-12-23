# Exclusão mensal de lançamentos

Na tela Lançamentos, use **Excluir mês** e escolha a competência. A confirmação informa o total de partidas e quantas pertencem a contrapartidas em outras empresas. Todos os lançamentos da empresa e plano na competência são considerados, em todas as planilhas, independentemente dos filtros da lista.

Pagamentos múltiplos e vínculos entre empresas são excluídos por inteiro. Ao excluir um mês que contém contrapartidas, o pagamento original vinculado também é excluído. Outras competências sem vínculo são preservadas. Cadastros e regras são preservados. Os registros ficam marcados como excluídos, com auditoria e cópia local anterior à operação.

A gravação é transacional e exige as mesmas revisões vistas na confirmação. Alterações concorrentes interrompem a exclusão inteira.

Validação: 47 testes existentes e de escopo mensal aprovados; teste adicional de exclusão pela contrapartida aprovado; build TypeScript/Vite aprovado. Dados fictícios em diretórios temporários.

## Restaurar pelo arquivo do Conciliador

A importação confirma explicitamente a restauração dos pagamentos excluídos presentes no arquivo. Ela reutiliza os IDs locais, mantém as verificações de consistência e atualiza as revisões dos vínculos entre empresas. Registros ativos são preservados. Depois de restaurar, importar novamente não duplica registros.

Excluir mês retira as planilhas vazias da seleção; a importação as reativa. Meses vazios de uma exclusão feita na versão anterior podem ser retirados usando Excluir mês novamente.

Verificação desta correção: 96 testes aprovados, teste adicional de restauração no banco de origem aprovado e build da interface aprovado. Todos os testes usam dados fictícios temporários.
