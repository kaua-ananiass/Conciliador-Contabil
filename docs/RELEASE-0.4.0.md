![Conciliador Cont?bil ? pagamentos organizados, contabilidade conectada](https://raw.githubusercontent.com/kaua-ananiass/Conciliador-Contabil/v0.4.0/docs/media/conciliador-cover.svg)

# Conciliador Cont?bil ? 0.4.0

**Do comprovante ? classifica??o, com a ajuda da Contia.** Uma vers?o com mais controle sobre os pagamentos, pesquisa fiscal mais pr?tica e acompanhamento visual das parcelas.

[**Baixar para Windows x64 ? 19,3 MB**](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/Conciliador-Contabil-0.4.0-Windows-x64-Setup.exe) ? [Conferir SHA-256](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/SHA256SUMS.txt)

---

## Contia: pe?a, confira e aplique

Corre??es de pagamentos existentes, inclusive m?ltiplos e em lote, com pr?via antes/depois. A Contia tamb?m prepara altera??es nas regras e configura??es locais, respeitando a empresa e o plano selecionados.

![Contia preparando uma altera??o de regra com os valores antes e depois e confirma??o para aplicar](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/contia-configuration-preview.png)

## A contabilidade aparece na pr?pria lista

Expanda um pagamento e veja **d?bitos, cr?ditos, descri??es das contas, documentos e totais**, sem abrir o formul?rio. A pr?via inclui todas as partidas dos pagamentos m?ltiplos.

![Lista de lan?amentos com pr?via cont?bil expandida e totais de d?bito e cr?dito](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/payment-inline-preview.png)

## Parcelamentos de todos os meses, em um s? lugar

Cards com cores por grupo, busca por nota ou fornecedor e indica??o dos pagamentos registrados. ? poss?vel come?ar pela parcela atual mesmo sem lan?amentos anteriores e vincular uma parcela j? cadastrada ao pagamento em edi??o.

![Parcelamentos organizados em cards com cores e quantidade de parcelas com pagamento](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/installment-history-cards.png)

Abra um card para conferir **datas, valores, compet?ncias, conta pagadora e pagamentos vinculados**. Previs?es e parcelas sem registro s?o diferenciadas de pagamentos realizados.

![Detalhes das parcelas com datas, valores e acesso aos pagamentos registrados](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/installment-history-details.png)

## Pesquisa fiscal mais pr?tica

Selecione v?rias notas, confira a soma e aplique os documentos ao pagamento. Os ?cones de **Data** e **Valor** alternam a ordena??o de todos os resultados, mantendo as notas selecionadas.

![Pesquisa fiscal com soma das notas selecionadas e controles de ordena??o por data e valor](https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v0.4.0/fiscal-sort.png)

## Tamb?m nesta vers?o

- Reordena??o das partidas cont?beis.
- Login autom?tico opcional com prote??o do usu?rio do Windows.
- Abertura com a Contia, barra de carregamento e transi??o para a tela inicial.

## Instala??o

Execute **Conciliador-Contabil-0.4.0-Windows-x64-Setup.exe**. Python, SQLAlchemy, openpyxl, psycopg2 e suas depend?ncias est?o inclu?dos. **N?o precisa instalar Python, Node ou Rust.**

O bootstrapper do Microsoft WebView2 est? inclu?do; se o runtime estiver ausente, sua instala??o poder? exigir internet. Os dados locais ficam no perfil do usu?rio, fora da pasta de instala??o. Configure as conex?es pelo aplicativo. Consultas Fiscal/Cont?bil e autentica??o ChatGPT dependem de rede e das permiss?es da sua instala??o. O editor Qt anterior n?o est? inclu?do.

## Valida??o

- **104 testes Python aprovados** na vers?o preparada para publica??o.
- Backend empacotado validado com base tempor?ria e empresa fict?cia.
- Instala??o NSIS conclu?da com sucesso e c?pia instalada iniciada.
- Arquivo SHA-256 dispon?vel junto ao instalador.

**Todas as imagens s?o demonstra??es com dados fict?cios.** N?o representam clientes, pagamentos ou conex?es reais. Nenhum banco operacional, comprovante ou credencial acompanha o pacote.

As propostas da Contia exigem revis?o no aplicativo e n?o gravam no Alterdata. O instalador ainda n?o possui assinatura digital; o Windows poder? exibir aviso de editor desconhecido.
