# Login automático dos bancos

Em **Configurações**, cada conexão (Contábil e Fiscal) tem a opção **Login automático**.

1. Confira servidor, banco e usuário e informe a senha.
2. Ative **Login automático**. O programa valida a conexão em modo somente leitura antes de guardar a senha.
3. Na próxima abertura, o programa recupera a senha e valida a conexão automaticamente, sem bloquear o restante da interface.

A configuração é independente para os dois bancos. Desativar remove a senha salva e mantém a conexão da sessão atual. **Esquecer senha** remove o login salvo e limpa a senha e o estado da sessão. Depois de editar uma senha salva, use **Testar conexão** para validar e atualizar a credencial protegida.

## Armazenamento

O módulo `aden/database_credentials.py` usa a proteção DPAPI já disponível no projeto. A credencial é cifrada para o usuário atual do Windows, sem gravação em texto aberto. Ela fica em `%LOCALAPPDATA%\ConciliadorContabil\connections\<identificador da base local>\`, fora da pasta do projeto e de suas exportações. Dados não sensíveis da conexão continuam no perfil JSON existente; esse perfil não recebe senhas.

Cada senha fica vinculada ao banco Contábil ou Fiscal, à base local do Conciliador e à identidade da conexão (servidor, porta, banco, usuário e SSL). Um perfil alterado não recebe automaticamente a senha de outra identidade. A credencial não acompanha o projeto ao copiá-lo para outro PC ou usuário Windows.

As senhas recuperadas são usadas apenas na memória da sessão pela ponte local do aplicativo. A resposta pública de inicialização informa somente quais conexões têm login automático. Falhas de recuperação e reconexão usam mensagens sem a senha. Se uma reconexão demorada terminar após o usuário esquecer a senha, a interface ignora essa resposta.

## Verificações

Na raiz: `.venv\Scripts\python.exe -m unittest tests.test_database_credentials tests.test_desktop_api`.

Em `studio`: `node check-database-login.mjs` e `npm run build`.

Os testes usam senhas fictícias, bases temporárias e consultas simuladas. O teste de proteção exercita o DPAPI real do Windows.
