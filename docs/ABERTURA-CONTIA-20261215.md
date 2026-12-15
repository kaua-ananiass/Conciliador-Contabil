# Contia: uma entrada mais fluida

A abertura do Conciliador ganhou uma sequência com a Contia em 2D, uma piscadinha em primeiro plano e uma transição de água que revela a interface. Ao chegar ao lugar dela, a tela continua estável.

## Aproximação e piscadinha

![Contia ampliada, piscando e apresentando os papéis de contas](assets/contia-abertura-piscadinha.png)

Depois do carregamento, a personagem se aproxima, passa à frente do nome do programa e pisca com um sorriso. Os papéis acompanham o movimento, e o corpo recebe uma leve compressão para deixar o retorno mais natural. O desenho permanece em 2D e sem mãos.

## A interface aparece com a onda

![Onda em azul e verde revelando a tela inicial com uma empresa fictícia](assets/contia-abertura-transicao.png)

A onda usa as cores do programa e acompanha o retorno da Contia. A abertura agora é uma camada visual, sem abrir ou fechar uma janela modal sobre o aplicativo. O foco e a interação são liberados ao terminar, sem reaplicar a animação da página.

## Retorno no modo janela

A origem do trajeto fica fixa em coordenadas da tela. O destino e a área coberta pela onda são atualizados durante o retorno, inclusive quando a janela muda de tamanho. A personagem chega ao mesmo ponto ocupado pela ilustração da interface.

## Os cinco commits

| Commit | Conteúdo |
| --- | --- |
| `feat(abertura): revelar a interface com uma transicao de agua` | Camada de abertura, onda pela tela inteira, preservação do foco e prevenção da piscada ao fechar. |
| `feat(contia): animar aproximacao piscadinha e papeis na abertura` | Aproximação em primeiro plano, piscadinha, sorriso, movimento dos papéis e compressão suave. |
| `fix(abertura): alinhar a chegada da Contia no modo janela` | Origem fixa, acompanhamento do destino e ajuste da onda durante o redimensionamento. |
| `test(abertura): cobrir piscadinha chegada e redimensionamento` | Verificação do movimento, alinhamento final, estabilidade da interface e preferência por movimento reduzido. |
| `docs(abertura): documentar a nova experiencia com imagens ficticias` | Esta apresentação, imagens demonstrativas e instruções de validação. |

## Validação

Na pasta `studio`:

```powershell
npm run build
node check-contia-welcome.mjs
$env:CONTIA_QA_WIDTH='1024'
$env:CONTIA_QA_HEIGHT='720'
node check-contia-welcome.mjs
```

Na raiz do repositório:

```powershell
python tools/check_publication.py
git diff --check origin/main...HEAD
```

A compilação e os testes automatizados passaram. Os cenários cobrem abertura em 1440 × 1050 e 1024 × 720, troca de tamanho durante o retorno, destino deslocado, aproximação, piscadinha, papéis, navegação após a abertura, tecla Escape e movimento reduzido. O teste também acompanha quadros da passagem final para verificar que a página permanece opaca e parada.

Os testes de interface usam Chrome com respostas simuladas. Eles não acessam o banco operacional, não executam lançamentos e não substituem a conferência visual no WebView2 do aplicativo nativo. Esta atualização não inclui um novo instalador.

## Dados das demonstrações

As imagens foram produzidas pelo teste automatizado com empresa, conta bancária e registros fictícios. A publicação contém somente código, testes, documentação e essas imagens. Não inclui credenciais, configurações de conexão, bancos locais, planilhas operacionais ou comprovantes.
