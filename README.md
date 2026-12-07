<p align="center">
  <img src="docs/media/conciliador-cover.svg" alt="Conciliador Contábil — pagamentos organizados, contabilidade conectada" width="1120" />
</p>

<p align="center">
  <a href="https://github.com/kaua-ananiass/Conciliador-Contabil/actions"><img alt="Verificações" src="https://github.com/kaua-ananiass/Conciliador-Contabil/actions/workflows/quality.yml/badge.svg" /></a>
  <img alt="Tauri 2" src="https://img.shields.io/badge/Tauri-2-101D28?style=flat-square&logo=tauri&logoColor=7DD3FC" />
  <img alt="React e TypeScript" src="https://img.shields.io/badge/React-TypeScript-101D28?style=flat-square&logo=react&logoColor=7DD3FC" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3.13-101D28?style=flat-square&logo=python&logoColor=34D399" />
  <img alt="Dados locais" src="https://img.shields.io/badge/Dados-locais-064E3B?style=flat-square" />
</p>

<h1 align="center">Conciliador Contábil</h1>
<p align="center">Do comprovante à classificação, com uma experiência visual e a ajuda da Contia.</p>
<p align="center">
  <a href="#começar">Começar</a> · <a href="#o-que-o-projeto-faz">Recursos</a> · <a href="#a-experiência">Interface</a> · <a href="docs/ARQUITETURA.md">Arquitetura</a> · <a href="docs/PUBLICACAO.md">Branches e commits</a>
</p>

## O que o projeto faz

Aplicativo Windows para organizar pagamentos, conferir partidas de débito e crédito, consultar fontes fiscais e contábeis autorizadas e preparar a exportação em Excel. O núcleo usa uma base local; a interface principal combina React, TypeScript e Tauri.

| Área | Como ajuda |
| --- | --- |
| **Lançamentos por etapas** | Data, empresa, fornecedor, documento, descrição, conta e valor em cards com transições em perspectiva. |
| **Classificação contábil** | Partidas editáveis, histórico, prévia e totais para conferir o equilíbrio. |
| **Contia** | Chat com anexos, respostas formatadas e propostas locais de pagamentos e regras. |
| **Regras** | Organização por empresa e plano, busca, pausa e cards com detalhes no verso. |
| **Fiscal e Contábil** | Consultas somente leitura, com parâmetros e fontes identificadas. |
| **Planilhas e parcelamentos** | Importação, vínculos locais, acompanhamento de parcelas e exportação. |
| **Integrações** | Catálogo de clientes e servidor MCP opcional, configurados pelo responsável pela instalação. |

## A experiência

<p align="center"><img src="docs/media/fluxo-pagamento.png" alt="Classificação contábil na etapa final do lançamento, com totais e histórico em destaque" width="1120" /></p>

**Um campo por vez.** Enter avança e transfere o foco imediatamente. É possível voltar sem perder o preenchimento. A última etapa reúne a classificação, a prévia e o complemento histórico.

<p align="center"><img src="docs/media/regras-contia.png" alt="Demonstração com regras em cards e espaço amplo para conversar com a Contia" width="1120" /></p>

As imagens são demonstrações com dados fictícios. Não representam empresas, pagamentos ou conexões de uma instalação real.

## Começar

### Requisitos

- Windows com Microsoft Edge WebView2.
- Python 3.13 e Node.js com npm.
- Rust estável e as ferramentas de compilação C++ necessárias ao Tauri no Windows.
- PostgreSQL é opcional: use apenas uma conta de leitura autorizada para as fontes remotas.

```powershell
git clone https://github.com/kaua-ananiass/Conciliador-Contabil.git
Set-Location Conciliador-Contabil
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-Location studio
npm ci
npm run tauri:dev
```

Depois da instalação inicial, `Dev-Aden-Studio.cmd` inicia o ambiente de desenvolvimento a partir da raiz do checkout.

**A primeira execução não contém o cadastro de um escritório.** Crie sua empresa, confirme o plano de contas e configure as conexões pela interface. Não há senhas, bancos operacionais, planilhas ou histórico de conversas neste repositório. Exemplos de regras e testes usam referências fictícias e precisam ser adaptados antes do uso real.

Leia o [guia de desenvolvimento](docs/DESENVOLVIMENTO.md) para testes, portas e compilação.

## Como os dados circulam

```mermaid
flowchart LR
  UI[React + TypeScript] --> IPC[Tauri / Rust]
  IPC --> API[Backend Python]
  API --> LOCAL[(SQLite local)]
  API -->|somente leitura| REMOTE[(Fiscal / Contábil)]
  IPC --> AI[Contia / ChatGPT]
  API --> EXPORT[Exportação Excel]
```

A conexão com o banco remoto não publica lançamentos no Alterdata. Pagamentos e regras são registrados localmente. A Contia trabalha dentro do escopo da empresa e do plano selecionados; consultas remotas dependem da conexão configurada e das permissões do usuário do banco.

## Segurança e privacidade

- Dados operacionais, anexos, exportações e estados de autenticação ficam fora do Git.
- As credenciais locais usam a proteção disponível no Windows; senhas de consulta são informadas pela instalação.
- Testes automatizados usam diretórios temporários e respostas simuladas.
- O verificador de publicação bloqueia arquivos e padrões de credenciais que não devem ser versionados.
- Os anexos enviados à Contia seguem a ação de envio do usuário; revise o material antes de compartilhar com o provedor de IA.

Veja [SEGURANCA.md](SEGURANCA.md) e [o escopo da publicação](docs/PRIVACIDADE-PUBLICACAO.md).

## Estrutura

```text
aden/                       regras de domínio, persistência e consultas
studio/src/                 interface React e componentes da Contia
studio/src-tauri/           integração nativa, IPC e autenticação
integrations/conciliador_mcp/ servidor MCP opcional de consultas
tests/                      testes Python com dados fictícios
studio/qa/                  cenários isolados de interface
tools/                      verificações e scripts de desenvolvimento
docs/                       guias, imagens e histórico da publicação
```

O editor PySide6 anterior é mantido no código como parte da evolução do projeto. A interface principal desta publicação é a Tauri.

## Branches e histórico

Esta primeira publicação foi organizada em **dez branches encadeadas, com dez commits próprios em cada etapa**. Os commits importam módulos existentes, seus testes e a documentação correspondente; não representam cem funcionalidades novas.

Use `main` para obter o projeto completo. As branches intermediárias documentam a organização da importação e podem depender das etapas seguintes para compilar. O [mapa da publicação](docs/PUBLICACAO.md) explica a sequência e relaciona os cem commits.

## Contribuir

Confira [CONTRIBUTING.md](CONTRIBUTING.md), execute os testes e use dados fictícios ao abrir uma issue ou propor uma alteração. As licenças dos recursos de terceiros mantidos no código estão listadas em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
