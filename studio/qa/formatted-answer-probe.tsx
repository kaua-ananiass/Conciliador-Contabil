import React from 'react';import {createRoot} from 'react-dom/client';import {AnimatedAnswer} from '../src/components/ImpostoResponse';import '../src/style.css';import '../src/aden-theme.css';import '../src/neon-theme.css';
const sample=`## Comprovante identificado
O pagamento de **R$ 50,00** para **Transportadora Exemplo** foi registrado em 29/10/2025.

| Campo | Informação |
| :--- | :--- |
| Documento | NF 5892 |
| Valor pago | R$ 50,00 |
| Juros e multa | Não identificados no comprovante |
| Conta de origem | Itaú · pessoa física |

## O que falta confirmar
> A conta de origem não consta entre as contas pagadoras cadastradas da empresa.

- Confirme a empresa responsável pelo pagamento.
- Informe se haverá **reembolso** à pessoa que pagou.

### Próximo passo
1. Confirme se a **NF 5892** pertence a esta empresa.
2. Verifique se a obrigação já foi contabilizada.
3. Revise a proposta antes de aplicar.

Qual empresa deve assumir esse pagamento?`;
(window as any).__unsafe=false;
createRoot(document.getElementById('root')!).render(<div className="app"><header className="topbar">Contia</header><main className="page"><div className="imposto-conversation" style={{maxWidth:820,margin:'0 auto'}}><div className="guia-message assistant"><span className="guia-message-author">Contia</span><AnimatedAnswer text={sample} animate/></div><div className="plain-answer"><AnimatedAnswer text="Valor R$ 1.250,00 em 01/12/2026, documento NF 123. Texto preservado." animate={false}/></div><div className="safe-answer"><AnimatedAnswer text={'[Link perigoso](javascript:alert(1))\n\n<script>window.__unsafe=true</script>\n\n[Documentação](https://example.com)'} animate={false}/></div></div></main></div>);
