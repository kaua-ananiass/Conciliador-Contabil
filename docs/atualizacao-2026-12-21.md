# Instalador atualizado em 21/12/2026

Ao abrir uma contrapartida de pagamento entre empresas pela lista, o Conciliador
localiza o pagamento de origem e carrega sua empresa, plano e planilha antes de
abrir o editor. A contrapartida continua vinculada e não é editada isoladamente.
Vínculos incompletos ou origens indisponíveis retornam uma mensagem de erro.

A prévia contábil continua mostrando as partidas da empresa consultada. Navegar
até a origem não cria pagamentos nem altera os registros existentes.

O empacotamento NSIS agora verifica o código de saída das ferramentas nativas,
evitando que mensagens informativas enviadas ao stderr interrompam o processo
no Windows PowerShell. Python e bibliotecas do backend acompanham o instalador.

## Verificações

- Teste da navegação na interface, incluindo troca de empresa e plano.
- Testes dos vínculos recíprocos e de origem excluída.
- Compilação TypeScript/Vite e testes unitários da interface.
- Teste do backend empacotado com uma base temporária e dados fictícios.
- Verificação dos arquivos publicáveis sem credenciais ou bancos operacionais.

O instalador substitui o anexo NSIS da release `v0.4.0`; a tag original e o link
de download são mantidos. A configuração das conexões permanece no aplicativo.
