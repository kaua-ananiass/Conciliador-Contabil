# Conferência na lista de pagamentos

O indicador de conferência agora é um botão. Clique em **Revisar** para marcar
o pagamento como conferido. O selo recebe um check e preenchimento verde, e a
linha ganha uma borda lateral e fundo verde suave. Clique em **Conferido** para
retornar à revisão.

A conferência é salva em todas as partidas do pagamento, inclusive múltiplos,
sem alterar contas, documentos ou valores. O contador de pendências acompanha
a mudança. O estado é preservado ao recarregar o aplicativo.

Durante o salvamento, o botão fica indisponível e indica o progresso. Revisões
desatualizadas e registros de outra empresa ou plano são rejeitados. Cada
alteração de conferência fica registrada na auditoria local.

Validação: testes da API com base temporária, teste da interface incluindo
reabertura, compilação de produção e teste do backend empacotado. Os exemplos
e a captura de tela usam somente dados fictícios.
