# Mapa da primeira publicação

Esta é uma importação organizada do projeto existente. São **100 commits não vazios**, distribuídos em **10 branches encadeadas**, cada uma acrescentando 10 commits próprios. O histórico herdado cresce de 10 até 100 commits; ele não representa cem funcionalidades desenvolvidas agora.

A branch `main` reúne o estado completo. Os pontos intermediários preservam a divisão da importação e podem depender dos módulos das etapas seguintes para compilar. Não faça dez merges sucessivos: todas as etapas já estão incluídas em `main`.

## Etapas

### 01 · `publicacao/01-fundacao`

Base: raiz. Acréscimo: 10 commits.

1. **chore: proteger dados locais e padronizar arquivos**
   - Escopo: `.gitignore`, `.gitattributes`, `.editorconfig`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.
2. **docs: explicar as variáveis locais de desenvolvimento**
   - Escopo: `.env.example`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.
3. **docs: apresentar o Conciliador com identidade Contia**
   - Escopo: `README.md`, `docs/media/conciliador-cover.svg`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.
4. **build: declarar dependências do serviço Python**
   - Escopo: `requirements.txt`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.
5. **feat: importar o ponto de entrada do aplicativo**
   - Escopo: `main.py`, `aden/__init__.py`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.
6. **build: registrar dependências reproduzíveis da interface**
   - Escopo: `studio/package.json`, `studio/package-lock.json`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.
7. **build: configurar TypeScript e tipos do ambiente**
   - Escopo: `studio/tsconfig.json`, `studio/src/env.d.ts`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.
8. **build: configurar o servidor Vite e a página principal**
   - Escopo: `studio/vite.config.ts`, `studio/index.html`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.
9. **build: importar manifesto e resolução de dependências Rust**
   - Escopo: `studio/src-tauri/Cargo.toml`, `studio/src-tauri/Cargo.lock`, `studio/src-tauri/build.rs`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.
10. **feat: definir janela nativa, permissões e ícones**
   - Escopo: `studio/src-tauri/tauri.conf.json`, `studio/src-tauri/capabilities/main.json`, `studio/src-tauri/icons/icon.ico`, `studio/src-tauri/icons/icon.png`.
   - Finalidade: Estabelece os arquivos de configuração e a apresentação da primeira publicação.

### 02 · `publicacao/02-dominio`

Base: `publicacao/01-fundacao`. Acréscimo: 10 commits.

11. **feat: importar conversões e validações do domínio**
   - Escopo: `aden/domain.py`, `studio/src/domain.ts`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.
12. **feat: importar modelos e migrações do banco local**
   - Escopo: `aden/models.py`, `aden/database.py`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.
13. **feat: importar leitura e exportação de planilhas**
   - Escopo: `aden/excel_io.py`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.
14. **feat: importar o serviço de lançamentos e auditoria**
   - Escopo: `aden/service.py`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.
15. **feat: importar campos de entrada e formatação**
   - Escopo: `aden/inputs.py`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.
16. **feat: importar identificação visual das linhas**
   - Escopo: `aden/row_colors.py`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.
17. **test: cobrir persistência e operações contábeis básicas**
   - Escopo: `tests/test_core.py`, `tests/__init__.py`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.
18. **test: cobrir cadernos e exclusão de lançamentos**
   - Escopo: `tests/test_workbooks.py`, `tests/test_delete.py`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.
19. **test: cobrir valores, juros e comentários internos**
   - Escopo: `tests/test_inputs.py`, `tests/test_interest.py`, `tests/test_comments.py`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.
20. **docs: descrever arquitetura e classificação contábil**
   - Escopo: `docs/ARQUITETURA.md`, `docs/CLASSIFICACAO.md`, `studio/src/domain.test.ts`.
   - Finalidade: Organiza regras contábeis, persistência local e testes de integridade do domínio.

### 03 · `publicacao/03-lancamentos`

Base: `publicacao/02-dominio`. Acréscimo: 10 commits.

21. **feat: importar comunicação da interface com o serviço**
   - Escopo: `desktop_backend.py`, `aden/desktop_api.py`, `studio/src/api.ts`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.
22. **feat: importar apresentação dos pagamentos**
   - Escopo: `aden/payment_ui.py`, `tests/test_payment_presentation.py`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.
23. **feat: importar o editor de pagamentos**
   - Escopo: `studio/src/PaymentWindow.tsx`, `studio/src/payment-card-layout.css`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.
24. **style: importar o espaço visual dos lançamentos**
   - Escopo: `studio/src/payment-experience.css`, `studio/src/payment-workspace.css`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.
25. **feat: importar navegação animada entre etapas**
   - Escopo: `studio/src/components/ui/works-wheel.tsx`, `studio/src/components/ui/works-wheel.css`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.
26. **feat: importar busca de documentos e campos de data**
   - Escopo: `studio/src/DocumentInput.tsx`, `studio/src/document-input.css`, `studio/src/DateRangeField.tsx`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.
27. **feat: importar sugestões de fornecedores ao digitar**
   - Escopo: `studio/src/SupplierInput.tsx`, `studio/src/SupplierInput.test.ts`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.
28. **feat: importar identificação de pagamentos entre empresas**
   - Escopo: `aden/intercompany.py`, `studio/src/Intercompany.tsx`, `studio/src/intercompany.css`, `tests/test_intercompany.py`, `tests/test_auto_payment_bank.py`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.
29. **feat: importar painel de lançamentos e indicadores**
   - Escopo: `studio/src/main.tsx`, `studio/src/OverviewCards.tsx`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.
30. **test: documentar e verificar o fluxo de pagamentos**
   - Escopo: `docs/LANCAMENTOS.md`, `tests/test_desktop_api.py`, `studio/check-payment-steps.mjs`, `studio/check-date-fields.mjs`.
   - Finalidade: Importa a experiência de pagamentos por etapas e os vínculos entre interface e serviço local.

### 04 · `publicacao/04-fiscal-contabil`

Base: `publicacao/03-lancamentos`. Acréscimo: 10 commits.

31. **feat: importar consultas do cadastro e plano contábil**
   - Escopo: `aden/alterdata.py`, `tests/test_alterdata.py`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.
32. **feat: importar pesquisa de notas fiscais**
   - Escopo: `aden/fiscal.py`, `tests/test_fiscal.py`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.
33. **feat: importar descoberta de fontes fiscais autorizadas**
   - Escopo: `aden/fiscal_sources.py`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.
34. **feat: importar catálogo de empresas do contábil**
   - Escopo: `aden/company_catalog.py`, `tests/test_company_catalog.py`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.
35. **feat: importar ferramentas de consulta da Contia**
   - Escopo: `aden/guia_queries.py`, `tests/test_guia_queries.py`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.
36. **feat: importar sugestões baseadas no histórico**
   - Escopo: `aden/history_suggestions.py`, `tests/test_history_suggestions.py`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.
37. **test: cobrir o catálogo de fornecedores fiscais**
   - Escopo: `tests/test_fiscal_suppliers.py`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.
38. **feat: importar vínculo entre nota e parcelamento**
   - Escopo: `aden/fiscal_installments_ui.py`, `tests/test_fiscal_installments.py`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.
39. **docs: explicar fontes fiscais e limites das consultas**
   - Escopo: `docs/FISCAL-CONTABIL.md`, `tests/test_history.py`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.
40. **feat: importar o seletor de empresas da interface**
   - Escopo: `studio/src/CompanySwitcher.tsx`, `studio/src/company-switcher.css`, `studio/check-company-switcher.mjs`.
   - Finalidade: Importa consultas externas somente de leitura e organização das empresas e fontes fiscais.

### 05 · `publicacao/05-editor-legado`

Base: `publicacao/04-fiscal-contabil`. Acréscimo: 10 commits.

41. **feat: importar o editor legado e seu tema**
   - Escopo: `aden/ui.py`, `aden/theme.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.
42. **feat: importar configuração contábil do editor legado**
   - Escopo: `aden/alterdata_ui.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.
43. **feat: importar seleção de empresas no editor legado**
   - Escopo: `aden/companies_ui.py`, `tests/test_companies_ui.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.
44. **feat: importar edição de comentários internos**
   - Escopo: `aden/comments_ui.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.
45. **feat: importar diálogo de consulta fiscal**
   - Escopo: `aden/fiscal_ui.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.
46. **feat: importar edição de múltiplas partidas**
   - Escopo: `aden/multiple_ui.py`, `tests/test_multiple.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.
47. **feat: importar editor de contratos parcelados**
   - Escopo: `aden/parcelamentos_ui.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.
48. **test: cobrir comportamento do editor legado**
   - Escopo: `tests/test_ui.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.
49. **test: cobrir divisão e classificação dos juros**
   - Escopo: `tests/test_interest_ui.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.
50. **docs: explicar ambiente de desenvolvimento e exportações**
   - Escopo: `docs/DESENVOLVIMENTO.md`, `tests/test_export_visibility.py`.
   - Finalidade: Preserva o editor PySide6 e os testes usados durante a evolução para Tauri.

### 06 · `publicacao/06-contia`

Base: `publicacao/05-editor-legado`. Acréscimo: 10 commits.

51. **feat: importar preparação e validação de propostas da Contia**
   - Escopo: `aden/guia.py`, `tests/test_guia.py`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.
52. **feat: importar a experiência de conversa em tela inteira**
   - Escopo: `studio/src/Guia.tsx`, `studio/src/guia.css`, `studio/src/imposto-minimal.css`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.
53. **feat: importar personagem e animações da Contia**
   - Escopo: `studio/src/components/ImpostoMascot.tsx`, `studio/src/components/imposto-mascot.css`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.
54. **feat: importar apresentação das etapas em andamento**
   - Escopo: `studio/src/components/ContiaWorking.tsx`, `studio/src/components/contia-working.css`, `studio/qa/contia-working-probe.tsx`, `studio/check-contia-working.mjs`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.
55. **feat: importar respostas formatadas e apresentação progressiva**
   - Escopo: `studio/src/components/FormattedAnswer.tsx`, `studio/src/components/formatted-answer.css`, `studio/src/components/ImpostoResponse.tsx`, `studio/qa/formatted-answer-probe.tsx`, `studio/check-formatted-answer.mjs`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.
56. **feat: importar armazenamento e navegação de conversas**
   - Escopo: `studio/src/components/imposto-chats.ts`, `studio/src/components/imposto-chats.test.ts`, `studio/src/components/ImpostoSidebar.tsx`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.
57. **feat: importar gaveta discreta do histórico**
   - Escopo: `studio/src/components/ImpostoHistoryDrawer.tsx`, `studio/src/components/imposto-history-drawer.css`, `studio/check-history-drawer.mjs`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.
58. **feat: importar boas-vindas e acompanhamento da resposta**
   - Escopo: `studio/src/components/ImpostoWelcome.tsx`, `studio/src/components/imposto-welcome.css`, `studio/src/components/hooks/use-chat-follow.ts`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.
59. **feat: importar campo de mensagem com ajuste de altura**
   - Escopo: `studio/src/components/ui/ai-input.tsx`, `studio/src/components/ui/ai-input.css`, `studio/src/components/hooks/use-auto-resize-textarea.ts`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.
60. **docs: explicar a Contia e as etapas de processamento**
   - Escopo: `studio/src/components/ui/components-ai-thought-chain.tsx`, `studio/src/components/ui/thought-chain.css`, `docs/CONTIA.md`.
   - Finalidade: Importa conversas, animações, histórico e apresentação de respostas da assistente Contia.

### 07 · `publicacao/07-regras-integracoes`

Base: `publicacao/06-contia`. Acréscimo: 10 commits.

61. **feat: importar cartas de regras com frente e verso**
   - Escopo: `studio/src/RuleCard.tsx`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.
62. **feat: importar biblioteca de regras com a Contia ao lado**
   - Escopo: `studio/src/RulesWorkspace.tsx`, `studio/src/rules-workspace.css`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.
63. **test: cobrir condições e aplicação das regras**
   - Escopo: `tests/test_rules.py`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.
64. **test: cobrir operações da biblioteca de regras**
   - Escopo: `tests/test_rules_workspace.py`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.
65. **feat: importar cliente Lumen e proteção das credenciais**
   - Escopo: `aden/lumen.py`, `aden/lumen_credentials.py`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.
66. **feat: importar configurações do catálogo Lumen**
   - Escopo: `studio/src/LumenSettings.tsx`, `studio/src/lumen.css`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.
67. **test: cobrir sincronização do catálogo de clientes**
   - Escopo: `tests/test_lumen.py`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.
68. **docs: explicar vínculos do catálogo e regras locais**
   - Escopo: `docs/LUMEN.md`, `docs/REGRAS.md`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.
69. **feat: importar armazenamento protegido e ferramentas nativas**
   - Escopo: `studio/src-tauri/src/secure_store.rs`, `studio/src-tauri/src/guia_tools.rs`, `studio/src-tauri/src/guia-instructions.txt`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.
70. **feat: importar conexão da Contia e comandos Tauri**
   - Escopo: `studio/src-tauri/src/chatgpt.rs`, `studio/src-tauri/src/main.rs`.
   - Finalidade: Importa biblioteca de regras, catálogo Lumen e integração nativa da assistente.

### 08 · `publicacao/08-parcelas-anexos`

Base: `publicacao/07-regras-integracoes`. Acréscimo: 10 commits.

71. **feat: importar contratos e pesquisa de parcelas**
   - Escopo: `aden/parcelamentos.py`, `tests/test_installments.py`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.
72. **feat: importar sincronização de parcelas com planilhas**
   - Escopo: `aden/installment_sync.py`, `tests/test_installment_sync.py`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.
73. **test: cobrir escolha da aba da empresa na importação**
   - Escopo: `tests/test_installment_sheets.py`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.
74. **feat: importar armazenamento e prévia dos anexos**
   - Escopo: `studio/src/components/receipt-files.ts`, `studio/src/components/ReceiptPreview.tsx`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.
75. **feat: importar área de seleção e arraste de arquivos**
   - Escopo: `studio/src/components/ui/file-upload.tsx`, `studio/src/components/ui/file-upload.css`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.
76. **test: importar geração de dados fictícios do Studio**
   - Escopo: `qa/seed_studio.py`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.
77. **docs: explicar parcelas e conferência dos vínculos**
   - Escopo: `docs/PARCELAMENTOS.md`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.
78. **test: importar cenário integrado de regras e Contia**
   - Escopo: `studio/qa/rules-workspace-probe.tsx`, `studio/check-rules-workspace.mjs`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.
79. **test: importar gerador fictício de comprovante**
   - Escopo: `studio/qa/receipt-fixture.mjs`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.
80. **docs: explicar análise de anexos e revisão das propostas**
   - Escopo: `docs/ANEXOS.md`.
   - Finalidade: Importa parcelamentos e anexos com fixtures fictícias e recursos de demonstração.

### 09 · `publicacao/09-mcp`

Base: `publicacao/08-parcelas-anexos`. Acréscimo: 10 commits.

81. **feat: importar servidor MCP de consultas fiscais e contábeis**
   - Escopo: `integrations/conciliador_mcp/servidor.py`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.
82. **feat: importar iniciador e configuração protegida do MCP**
   - Escopo: `integrations/conciliador_mcp/iniciar.py`, `integrations/conciliador_mcp/credenciais.py`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.
83. **feat: importar interface e inicialização em segundo plano**
   - Escopo: `integrations/conciliador_mcp/interface.py`, `integrations/conciliador_mcp/executavel.py`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.
84. **feat: importar política de exemplo e geração de permissões**
   - Escopo: `integrations/conciliador_mcp/gerar_permissoes.py`, `integrations/conciliador_mcp/politica-mcp.exemplo.json`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.
85. **feat: importar validação de consultas e política de fontes**
   - Escopo: `integrations/conciliador_mcp/universal/guard.py`, `integrations/conciliador_mcp/universal/policy.py`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.
86. **feat: importar catálogo e sessões de leitura do MCP**
   - Escopo: `integrations/conciliador_mcp/universal/database.py`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.
87. **feat: importar exportações controladas e ferramentas universais**
   - Escopo: `integrations/conciliador_mcp/universal/exports.py`, `integrations/conciliador_mcp/universal/tools.py`, `integrations/conciliador_mcp/universal/__init__.py`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.
88. **feat: importar módulos de consulta do pacote portátil**
   - Escopo: `integrations/conciliador_mcp/aden/alterdata.py`, `integrations/conciliador_mcp/aden/domain.py`, `integrations/conciliador_mcp/aden/fiscal.py`, `integrations/conciliador_mcp/aden/fiscal_sources.py`, `integrations/conciliador_mcp/aden/__init__.py`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.
89. **test: cobrir servidor, interface e política MCP**
   - Escopo: `tests/test_conciliador_mcp.py`, `tests/test_mcp_interface.py`, `tests/test_mcp_universal.py`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.
90. **docs: explicar configuração e empacotamento do MCP**
   - Escopo: `integrations/conciliador_mcp/requirements.txt`, `tools/build-conciliador-mcp.ps1`, `docs/MCP.md`.
   - Finalidade: Importa servidor opcional de consultas com política, limites e proteção das configurações.

### 10 · `publicacao/10-qualidade-publicacao`

Base: `publicacao/09-mcp`. Acréscimo: 10 commits.

91. **style: importar tema escuro e identidade visual do Studio**
   - Escopo: `studio/src/style.css`, `studio/src/aden-theme.css`, `studio/src/neon-theme.css`, `studio/public/theme-init.js`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.
92. **style: importar tipografia local e respectivas licenças**
   - Escopo: `studio/src/assets/fonts/Montserrat-OFL.txt`, `studio/src/assets/fonts/Montserrat-Variable.ttf`, `studio/src/assets/fonts/PlusJakartaSans-OFL.txt`, `studio/src/assets/fonts/PlusJakartaSans-Variable.ttf`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.
93. **build: importar iniciadores e empacotamento do aplicativo**
   - Escopo: `Abrir-Aden-Studio.cmd`, `Abrir-Conciliador-Contabil.cmd`, `Dev-Aden-Studio.cmd`, `tools/build.ps1`, `tools/build-studio.ps1`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.
94. **security: verificar a publicação sem dados da instalação**
   - Escopo: `tools/check_publication.py`, `SEGURANCA.md`, `docs/PRIVACIDADE-PUBLICACAO.md`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.
95. **test: importar executor e documentação da validação**
   - Escopo: `tools/run_tests.py`, `docs/TESTES.md`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.
96. **docs: orientar contribuições e atribuir recursos de terceiros**
   - Escopo: `CONTRIBUTING.md`, `THIRD_PARTY_NOTICES.md`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.
97. **ci: verificar serviço e interface no GitHub Actions**
   - Escopo: `.github/workflows/quality.yml`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.
98. **docs: adicionar modelo de revisão de alterações**
   - Escopo: `.github/PULL_REQUEST_TEMPLATE.md`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.
99. **docs: mostrar a interface com exemplos fictícios reproduzíveis**
   - Escopo: `docs/media/fluxo-pagamento.png`, `docs/media/regras-contia.png`, `studio/qa/publication-demo.mjs`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.
100. **docs: registrar branches, commits e resultado da validação**
   - Escopo: `docs/PUBLICACAO.md`, `docs/VALIDACAO.md`.
   - Finalidade: Finaliza identidade visual, documentação, imagens fictícias e verificações da publicação completa.

