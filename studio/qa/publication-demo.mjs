// README captures: only fictional in-memory fixtures, no database or account.
import {chromium} from '@playwright/test';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
const media=new URL('../../docs/media/',import.meta.url);await mkdir(media,{recursive:true});
const character=await readFile(new URL('../src/components/ImpostoMascot.tsx',import.meta.url),'utf8');
let mascot=character.slice(character.indexOf('<svg '),character.indexOf('</svg>')+6).replace(/className=/g,'class=').replace(/strokeWidth=/g,'stroke-width=').replace(/strokeLinecap=/g,'stroke-linecap=').replace(/fillOpacity=/g,'fill-opacity=').replace(/strokeOpacity=/g,'stroke-opacity=').replace(/style=\{\{[^}]*\}\}/g,'');
mascot=mascot.replace('<svg ','<svg x="910" y="90" width="220" height="280" ');
const banner=`<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="480" viewBox="0 0 1280 480"><defs><radialGradient id="a"><stop stop-color="#123a48"/><stop offset="1" stop-color="#050b14"/></radialGradient></defs><rect width="1280" height="480" rx="24" fill="#050b14"/><rect x="1" y="1" width="1278" height="478" rx="24" fill="url(#a)" stroke="#1b3544"/><style>.contia-prop,.contia-happy-smile{display:none}text{font-family:Inter,Segoe UI,sans-serif}</style><text x="76" y="104" fill="#34d399" font-size="13" letter-spacing="4">CLAREZA PARA CADA LANÇAMENTO</text><text x="72" y="186" fill="#e2e8f0" font-size="57" font-weight="650">Conciliador Contábil</text><text x="76" y="230" fill="#94afc1" font-size="21">Pagamentos organizados. Contabilidade conectada.</text><path d="M76 290H800" stroke="#22414d"/><text x="76" y="335" fill="#7dd3fc" font-size="17">Lançamentos por etapas</text><text x="360" y="335" fill="#7dd3fc" font-size="17">Regras inteligentes</text><text x="616" y="335" fill="#7dd3fc" font-size="17">Consulta fiscal</text><text x="76" y="401" fill="#8aa9b9" font-size="15">Tauri + React · Dados locais · Integrações de leitura</text>${mascot}<text x="1020" y="402" text-anchor="middle" fill="#e2e8f0" font-size="23">Contia</text><text x="1020" y="429" text-anchor="middle" fill="#7dd3fc" font-size="13">Sua assistente contábil inteligente.</text></svg>`;
await writeFile(new URL('conciliador-cover.svg',media),banner);
const browser=await chromium.launch({channel:'chrome',headless:true});
const page=await browser.newPage({viewport:{width:1440,height:960},deviceScaleFactor:1});
const errors=[];page.on('pageerror',e=>errors.push(e.message));
const rules=[{id:1,contains:'Banco demonstração',supplier_name:'',debit:'',credit:'131',active:true},{id:2,contains:'',supplier_name:'Fornecedor Demonstração',debit:'81',credit:'',active:true}];
await page.exposeFunction('__demoInvoke',async({action})=>{
 if(action==='bootstrap')return {companies:[{id:1,name:'EMPRESA DEMONSTRAÇÃO LTDA',external_code:'101',tax_id:''}],profiles:{}};
 if(action==='plans')return [{id:1,name:'Plano demonstração'}];
 if(action==='context')return {workbooks:[{id:1,name:'Dezembro',period:'2026-12',mode:'manual'}],accounts:[{code:'81',description:'Fornecedores',active:true,verified:true,kind:'analitica'},{code:'131',description:'Banco demonstração',active:true,verified:true,kind:'analitica'}],banks:[],history_status:{}};
 if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
 if(action==='list')return {rows:[],raw_count:0};
 if(action==='guia_rules')return rules;
 if(['local_suppliers','guia_rule_values'].includes(action))return [];
 if(action==='identify_payment_bank')return {relation:null,credit:'131'};
 throw Error('Unmocked action '+action);
});
await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=r=>window.__demoInvoke(r);window.__ADEN_GUIA_TEST=async r=>r.action==='status'?{connected:false}:{};});
try{
 await page.goto('http://127.0.0.1:1435');
 await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();
 await page.getByRole('button',{name:/Novo pagamento/}).first().click();
 const dialog=page.getByRole('dialog',{name:'Novo pagamento',exact:true});await dialog.waitFor();
 const step=async i=>{await page.waitForFunction(i=>document.querySelector('.payment-wheel-progress>div>span')?.textContent===`ETAPA ${i+1} DE 8`,i);await page.waitForTimeout(750);};
 const next=async i=>{await dialog.getByRole('button',{name:'Continuar',exact:true}).click();await step(i);};
 await step(0);await dialog.locator('input[name=date]').fill('07/12/2026');await next(1);await next(2);
 await dialog.getByPlaceholder('Comece a digitar o fornecedor').fill('Fornecedor Demonstração');await next(3);
 await dialog.getByPlaceholder('Número da nota ou boleto').fill('1001');await next(4);
 await dialog.getByPlaceholder('Ex.: Parcela 1/3').fill('Parcela 1/3');await next(5);
 await dialog.getByPlaceholder('Banco ou origem do pagamento').fill('Banco demonstração');await next(6);
 await dialog.locator('input.money').fill('125000');await next(7);
 await dialog.getByLabel('Conta da partida 1',{exact:true}).fill('81');await page.waitForTimeout(900);
 await page.screenshot({path:new URL('fluxo-pagamento.png',media).pathname.replace(/^\/([A-Z]:)/,'$1')});
 await page.reload();await page.locator('.topbar nav').getByRole('button',{name:'Regras',exact:true}).click();
 await page.locator('.rule-card').first().waitFor();await page.waitForTimeout(1500);
 await page.screenshot({path:new URL('regras-contia.png',media).pathname.replace(/^\/([A-Z]:)/,'$1')});
 if(errors.length)throw Error(errors.join('\n'));
 console.log('Created banner and two screenshots with fictional fixtures.');
}finally{await browser.close();}
