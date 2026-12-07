# Testes e cenários de demonstração

Os testes Python criam bases temporárias. Os testes de interface isolam a comunicação com o backend e usam respostas fictícias. Não configure uma conexão real para executar a suíte automatizada.

Para executar a suíte completa, instale também `integrations/conciliador_mcp/requirements.txt` no ambiente de testes. Isso fornece as dependências dos testes do servidor opcional. O executor usa o pacote `tests` para preservar as importações relativas entre fixtures.

O verificador de publicação inspeciona os arquivos que serão versionados. O build do frontend confere tipos e gera os recursos web. `cargo check` confere a integração Rust quando o ambiente nativo estiver instalado.

Os cenários de navegador em `studio/check-*.mjs` exigem Chrome e um servidor Vite na porta indicada no próprio cenário. Eles não devem executar cliques em sistemas de produção.
