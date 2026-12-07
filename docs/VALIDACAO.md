# Validação da publicação

As verificações foram executadas na cópia sanitizada, com exemplos fictícios. Não foi utilizada uma conexão real ao Fiscal, ao Contábil ou a uma conta de IA para validar esta publicação.

| Verificação | Resultado local |
| --- | --- |
| Python | 271 testes distintos verificados: suíte geral seguida da repetição direcionada dos casos afetados pelos ajustes de fixtures e dependências. |
| MCP | 40 testes aprovados, incluídos no conjunto Python. |
| Interface | 11 testes Vitest aprovados. |
| Navegador | Fluxo por etapas, validação, foco após Enter e salvamento aprovados com dados fictícios. |
| Compilação web | TypeScript e Vite aprovados. |
| Integração nativa | `cargo check --locked` aprovado. |
| Publicação | 214 arquivos revisados; nenhuma ocorrência nos padrões bloqueados pelo verificador. |

- A interface passa pelos testes Vitest e pela compilação TypeScript/Vite.
- O pacote nativo é verificado com `cargo check --locked`.
- As ferramentas MCP são verificadas com respostas simuladas, incluindo política, paginação e armazenamento protegido.
- As imagens do README são capturas da interface real com dados fornecidos em memória pelo cenário `studio/qa/publication-demo.mjs`.
- O verificador de publicação e a revisão dos arquivos antecedem a criação do histórico público.

O workflow de qualidade repete a validação do serviço Python e da interface em Windows. As integrações dependem das credenciais e permissões configuradas por cada instalação; os testes simulados não substituem a homologação dessas conexões.
