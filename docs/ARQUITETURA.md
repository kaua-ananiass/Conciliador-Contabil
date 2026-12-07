# Arquitetura

O React mantém a interação e o estado visual. O Tauri transporta solicitações estruturadas para o backend e integra recursos nativos. O Python aplica as regras de domínio, confere o escopo e persiste as operações locais.

| Camada | Responsabilidade |
| --- | --- |
| `studio/src` | Formulários, busca, etapas, regras e chat. |
| `studio/src-tauri/src` | IPC, autenticação da Contia, credenciais e chamada do backend. |
| `aden/desktop_api.py` | Despacho das operações de aplicação. |
| `aden/service.py` | Regras e transações da base local. |
| `aden/alterdata.py`, `fiscal.py` | Consultas remotas parametrizadas e somente leitura. |
| `integrations/conciliador_mcp` | Servidor independente e opcional de consultas. |

O diretório de dados pertence à instalação e não ao código publicado. Cada operação deve conferir a empresa e o plano; identificadores de outra empresa não devem ser aceitos só porque existem na base.
