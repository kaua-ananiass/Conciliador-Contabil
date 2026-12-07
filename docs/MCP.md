# Integração MCP opcional

O servidor em `integrations/conciliador_mcp` expõe consultas em transporte stdio. Ele tem dependências e configuração próprias; não é necessário para usar os lançamentos locais.

Use `politica-mcp.exemplo.json` como referência para definir o escopo autorizado. A política efetiva, as credenciais e os arquivos gerados devem permanecer fora do repositório.

Não há identificador de túnel ou chave de execução preenchidos. Configure um cliente de túnel e uma conta do banco autorizados pela sua organização. Ferramentas de metadados e de consulta não elevam permissões nem exigem que se forneça uma conta de superusuário.

As integrações de leitura são opcionais. A conta de quem usa o chat não altera automaticamente o escopo do servidor configurado pelo responsável pela instalação.
