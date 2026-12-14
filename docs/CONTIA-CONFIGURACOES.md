# Contia: alterações pelo chat

A Contia pode preparar alterações nos registros locais da empresa e do plano selecionados, em vez de orientar uma edição manual.

| Recurso | Ações disponíveis |
| --- | --- |
| Pagamentos | Criar, editar campos e partidas, corrigir contas em lote, inclusive múltiplos |
| Regras | Criar, alterar condição/fornecedor/débito/crédito, ativar, pausar e excluir |
| Contas pagadoras | Cadastrar, editar nome, banco, agência, número, conta de crédito, estado e observações |
| Planilhas | Consultar e renomear, preservando competência e lançamentos |

## Exemplo

“Mantenha a regra do Bradesco. Na regra Empresa Beta, altere o crédito para 786. Na regra Empresa Alfa, altere o crédito para 131 e a condição para Banco do Brasil - 0002-0 - Posto Empresa Alfa.”

A ferramenta `consultar_configuracoes` retorna os IDs atuais e inclui registros pausados/inativos. As propostas de edição mostram os campos antes/depois. **Aplicar alterações** grava a mudança no registro original. Não cria regras substitutas nem altera pagamentos antigos automaticamente. Para atualizar o histórico, solicite também a correção dos pagamentos.

Na tela de Regras, a criação mantém o comportamento anterior de aplicação automática. Edições e exclusões aguardam revisão. Propostas pendentes sobrevivem ao recarregamento do chat. O aplicativo recusa campos não implementados, contas contábeis inválidas, registros fora do escopo e configurações modificadas depois da prévia. Reaplicar a mesma proposta não duplica a operação.

As ações não concedem SQL livre, acesso a credenciais, escrita no Alterdata ou controle irrestrito do computador. Vínculos contábeis entre empresas continuam exigindo revisão pelo formulário.

## Desenvolvimento e validação

Reinicie `npm run tauri:dev` em `studio` para carregar a ferramenta e as instruções compiladas no Rust.

- `tests/test_guia_configuration.py`: caso das regras Empresa Alfa/Empresa Beta/Bradesco, pausa, exclusão, concorrência, contas pagadoras, planilhas e escopo.
- `studio/check-contia-configuration.mjs`: prévia, aplicação no chat e na tela de Regras, preservação no recarregamento e ausência de aplicação antecipada.
- Testes existentes de pagamentos, consultas e propostas preservados.

Nenhum registro real é modificado por esses testes; são usados dados fictícios e bancos temporários.
