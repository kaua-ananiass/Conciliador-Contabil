# Mapa de vínculos

Na versão 0.4.8, o mapa foi movido para a aba **Vínculos**, ao lado de Parcelamentos na navegação principal. Ele ocupa a área abaixo do cabeçalho e carrega todos os meses da empresa e plano selecionados, independentemente dos filtros usados na tela Lançamentos. Os controles flutuantes permitem filtrar por mês, fornecedor, documento ou banco. O botão de atualizar recarrega os pagamentos. O cabeçalho continua acessível para trocar de empresa. A abertura de um pagamento utiliza a edição existente.

Na tela Lançamentos, escolha **Mapa de vínculos**. O seletor de pagamento considera os filtros da lista. Cada árvore mostra um pagamento e as conexões registradas, sem inferir vínculos por nome ou valor semelhante.

Na versão 0.4.4, **Todos os vínculos** é a seleção inicial. Ela reúne as árvores com conexão entre empresas nos filtros atuais, sem repetir origens, e informa quantos pagamentos não possuem vínculo. Para consultar a empresa inteira, selecione Todos os meses e limpe a busca e as datas. A seleção individual continua disponível. As árvores são posicionadas em faixas de duas colunas com alturas calculadas para evitar sobreposição. O mapa continua sendo apenas de leitura.

Na versão 0.4.6, **Agrupar por fornecedor** reúne as origens em um card maior, com uma linha visual por pagamento. Cada linha mantém documento, data, valor, empresa titular, banco e contas. A conexão sai da altura da respectiva nota e chega à contrapartida correta. O card mostra o total dos pagamentos visíveis, sem somar novamente as contrapartidas. O agrupamento usa CPF/CNPJ quando disponível; sem documento fiscal do fornecedor, usa o nome normalizado completo, sem aproximação. Nomes iguais com CNPJs distintos permanecem separados. Desmarcar a opção restaura a árvore detalhada. Nenhum cadastro ou lançamento é alterado.

O pagamento original se conecta às suas partidas. A contrapartida aparece abaixo, conectada às contas da outra empresa. O mapa permite arrastar o fundo, ampliar pela roda do mouse, usar os controles de zoom e centralizar a árvore inteira.

Verde indica vínculo registrado consistente. Amarelo indica divergência de valores, revisão ou identificação. Vermelho indica origem ou contrapartida ausente. Os avisos não corrigem nem alteram dados. Uma seta no pagamento abre a edição existente; contrapartidas direcionam ao original.

A consulta valida empresa e plano do pagamento selecionado, resolve os vínculos dentro do banco local e inclui descrições do plano de cada empresa. Não faz gravações. O mapa não substitui uma auditoria global de pagamentos não vinculados.

Verificação: testes de mapa completo nos dois sentidos, contrapartida excluída, pagamento sem vínculo e rejeição de outra empresa. Teste em navegador com dados fictícios: seis blocos, cinco conexões, arraste, zoom, centralização, abertura de pagamento e janela de 920 pixels.
