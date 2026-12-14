# Conciliador Contabil 0.4.0

## Novidades
- Contia pode propor correcoes de pagamentos existentes, inclusive multiplos e em lote, e gerenciar regras e configuracoes locais.
- Pesquisa fiscal com selecao de varias notas, soma e ordenacao por data/valor.
- Historico de parcelamentos de todas as competencias, escolha da parcela atual e vinculo a parcelas existentes.
- Previa contabil expansivel na lista de pagamentos e reordenacao das partidas.
- Nova abertura com Contia, progresso de carregamento e transicao para a tela inicial.

## Instalacao
Execute o instalador NSIS para Windows x64. Python, SQLAlchemy, openpyxl, psycopg2 e suas dependencias sao incluidos. Nao exige instalar Python, Node ou Rust. O bootstrapper do Microsoft WebView2 esta incluido; se o runtime estiver ausente, sua instalacao pode exigir internet.

Os dados locais ficam no perfil do usuario, fora da pasta do instalador. Configure as conexoes no aplicativo. Acesso ao servidor Fiscal/Contabil e autenticacao ChatGPT exigem rede e autorizacoes proprias. O editor Qt anterior nao faz parte deste instalador.

## Validacao e limites
O pacote nao inclui bancos operacionais, anexos, comprovantes ou credenciais. Codigo publico utiliza exemplos ficticios e defaults locais. O instalador nao possui assinatura digital e o Windows pode mostrar aviso de editor desconhecido. As propostas da Contia exigem revisao no aplicativo e nao gravam no Alterdata.
