![Conciliador Contábil — pagamentos organizados, contabilidade conectada](https://raw.githubusercontent.com/kaua-ananiass/Conciliador-Contabil/v0.4.0/docs/media/conciliador-cover.svg)

# Conciliador Contábil — 0.4.0

**Do comprovante à classificação, com a ajuda da Contia.** Uma versão com mais controle sobre os pagamentos, pesquisa fiscal mais prática e acompanhamento visual das parcelas.

[**Baixar para Windows x64 — 19,3 MB**](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/Conciliador-Contabil-0.4.0-Windows-x64-Setup.exe) — [Conferir SHA-256](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/SHA256SUMS.txt)

---

## Contia: peça, confira e aplique

Correções de pagamentos existentes, inclusive múltiplos e em lote, com prévia antes/depois. A Contia também prepara alterações nas regras e configurações locais, respeitando a empresa e o plano selecionados.

![Contia preparando uma alteração de regra com os valores antes e depois e confirmação para aplicar](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/contia-configuration-preview.png)

## A contabilidade aparece na própria lista

Expanda um pagamento e veja **débitos, créditos, descrições das contas, documentos e totais**, sem abrir o formulário. A prévia inclui todas as partidas dos pagamentos múltiplos.

![Lista de lançamentos com prévia Contábil expandida e totais de débito e crédito](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/payment-inline-preview.png)

## Parcelamentos de todos os meses, em um só lugar

Cards com cores por grupo, busca por nota ou fornecedor e indicação dos pagamentos registrados. — possível começar pela parcela atual mesmo sem lançamentos anteriores e vincular uma parcela já cadastrada ao pagamento em edição.

![Parcelamentos organizados em cards com cores e quantidade de parcelas com pagamento](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/installment-history-cards.png)

Abra um card para conferir **datas, valores, competências, conta pagadora e pagamentos vinculados**. Previsões e parcelas sem registro são diferenciadas de pagamentos realizados.

![Detalhes das parcelas com datas, valores e acesso aos pagamentos registrados](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/installment-history-details.png)

## Pesquisa fiscal mais prática

Selecione várias notas, confira a soma e aplique os documentos ao pagamento. Os ícones de **Data** e **Valor** alternam a ordenação de todos os resultados, mantendo as notas selecionadas.

![Pesquisa fiscal com soma das notas selecionadas e controles de ordenação por data e valor](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/fiscal-sort.png)

## Também nesta versão

- Reordenação das partidas contábeis.
- Login automático opcional com proteção do usuário do Windows.
- Abertura com a Contia, barra de carregamento e transição para a tela inicial.

## Instalação

Execute **Conciliador-Contabil-0.4.0-Windows-x64-Setup.exe**. Python, SQLAlchemy, openpyxl, psycopg2 e suas dependências estão incluídos. **Não precisa instalar Python, Node ou Rust.**

O bootstrapper do Microsoft WebView2 está incluído; se o runtime estiver ausente, sua instalação poderá exigir internet. Os dados locais ficam no perfil do usuário, fora da pasta de instalação. Configure as conexões pelo aplicativo. Consultas Fiscal/Contábil e autenticação ChatGPT dependem de rede e das permissões da sua instalação. O editor Qt anterior não está incluído.

## Validação

- **104 testes Python aprovados** na versão preparada para publicação.
- Backend empacotado validado com base temporária e empresa fictícia.
- Instalação NSIS concluída com sucesso e cópia instalada iniciada.
- Arquivo SHA-256 disponível junto ao instalador.

**Todas as imagens são demonstrações com dados fictícios.** Não representam clientes, pagamentos ou conexões reais. Nenhum banco operacional, comprovante ou credencial acompanha o pacote.

As propostas da Contia exigem revisão no aplicativo e não gravam no Alterdata. O instalador ainda não possui assinatura digital; o Windows poderá exibir aviso de editor desconhecido.
