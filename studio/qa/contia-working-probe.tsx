import React from 'react';
import {createRoot} from 'react-dom/client';
import Contia from '../src/Guia';
import '../src/style.css';
import '../src/payment-workspace.css';
import '../src/aden-theme.css';
import '../src/neon-theme.css';
createRoot(document.getElementById('root')!).render(<div className="app"><header className="topbar">Contia</header><main className="page"><Contia company={{id:1,name:'Empresa de teste',tax_id:'',external_code:'101'}} plan={1} connections={{}} onApplied={async()=>{}} onViewPayment={()=>{}}/></main></div>);
