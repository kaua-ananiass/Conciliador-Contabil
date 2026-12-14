import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {mkdir} from 'node:fs/promises';
const root=fileURLToPath(new URL('.',import.meta.url));
const server=await createServer({root,server:{host:'127.0.0.1',port:0,strictPort:false}});await server.listen();
const browser=await chromium.launch({channel:'chrome',headless:true});
let saved=null,saveCalls=0;
try{
 const page=await browser.newPage({viewport:{width:1440,height:1050}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));await page.emulateMedia({reducedMotion:'reduce'});
 const settings={host:'fixture.invalid',port:5432,dbname:'fixture',user:'fixture',sslmode:'prefer'};
 const note={id:'42',record_key:'wfiscal.m00219:42',source_table:'wfiscal.m00219',fiscal_company_code:'219',number:'000123',supplier:'Fornecedor teste',source:'Entrada',amount_cents:121794,cancelled:'N',issue_date:'2026-01-01'};
 const groups=[
 {key:'note-123',color:0,document:'000123',supplier:'Fornecedor financeiro diferente',source:'registered',issue_date:'2026-01-01',invoice_cents:121794,total:4,recorded_count:2,remaining_count:2,last_payment:'2026-02-28',warnings:[],rows:[1,2,3,4].map((n,i)=>({id:77+i,number:n,total:4,amount_cents:n===4?30447:30449,paid_date:null,scheduled_date:`2026-${String(n).padStart(2,'0')}-28`,payments:n<3?[{id:90+n,date:`2026-${String(n).padStart(2,'0')}-28`,period:`2026-${String(n).padStart(2,'0')}`,workbook:n===1?'Janeiro':'Fevereiro',bank_name:'Banco exemplo',amount_cents:30449}]:[]}))},
 {key:'legacy',color:2,document:'999',supplier:'Fornecedor antigo',source:'detected',issue_date:null,invoice_cents:null,total:3,recorded_count:1,remaining_count:2,last_payment:'2025-12-10',warnings:['Identificado na descricao; confira o historico.'],rows:[{id:null,number:3,total:3,amount_cents:10000,paid_date:null,scheduled_date:null,payments:[{id:80,date:'2025-12-10',period:'2025-12',workbook:'Dezembro anterior',bank_name:'Banco antigo',amount_cents:10000}]}]}
 ];
 await page.exposeFunction('__installmentInvoke',async({action,payload:p})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Empresa de teste',external_code:'219'}],profiles:{fiscal:settings,contabil:settings}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:1,name:'Plano'}];
  if(action==='context')return {workbooks:[{id:1,name:'Janeiro',period:'2026-01',mode:'manual'}],accounts:['81','786'].map(code=>({code,description:'Conta '+code,active:true,verified:true,kind:'analitica'})),banks:[],history_status:{}};
  if(action==='installment_history'){const rows=groups.filter(g=>!p.search||(g.document+' '+g.supplier).toLowerCase().includes(p.search.toLowerCase()));return {groups:rows,total_count:rows.length,has_more:false,read_only:true,all_periods:true};}
  if(action==='list')return {rows:saved?[{id:99,...saved.form,period:'2026-01',payment_date:'2026-01-31',amount_cents:30449,installment:{id:77,number:1,total:4}}]:[],raw_count:saved?2:0};
  if(['local_suppliers','guia_rules','guia_rule_values'].includes(action))return [];
  if(action==='identify_payment_bank')return {relation:null,credit:'786'};
  if(action==='fiscal')return {notes:[note],total:1};
  if(action==='installment_catalog')return {rows:saved?[1,2,3,4].map((n,i)=>({id:77+i,number:n,total:4,document:'000123',supplier:note.supplier,amount_cents:n===4?30447:30449,invoice_cents:121794,scheduled_date:saved.installment.scheduled_dates[i],linked:n===1&&!p.entry_id})):[]};
  if(action==='installment_preview'){
   if(p.total<2||p.total>360||p.current<1||p.current>p.total||p.boleto_cents<=0)throw Error('Confira os valores.');
   const amounts=Array(p.total).fill(p.boleto_cents),index=p.current<p.total?p.total-1:p.total-2;amounts[index]+=note.amount_cents-amounts.reduce((a,b)=>a+b,0);if(amounts.some(a=>a<=0))throw Error('Confira o valor das parcelas.');
   const [day,month,year]=p.current_date.split('/').map(Number);
   const dates=p.scheduled_dates||amounts.map((_,i)=>{const target=new Date(year,month-1+i+1-p.current,1,12);target.setDate(Math.min(day,new Date(target.getFullYear(),target.getMonth()+1,0).getDate()));return [target.getFullYear(),String(target.getMonth()+1).padStart(2,'0'),String(target.getDate()).padStart(2,'0')].join('-');});
   return {amounts,scheduled_dates:dates,invoice_cents:note.amount_cents,rows:amounts.map((amount_cents,i)=>({number:i+1,total:p.total,amount_cents,scheduled_date:dates[i]}))};
  }
  if(action==='save_payment'){saved=p;saveCalls++;return {id:99};}
  if(action==='payment')return {id:99,editable:true,revision:1,revisions:{99:1},workbook:1,form:saved.form,parts:saved.parts,installment:{id:77,number:1,total:4,amount_cents:30449,invoice_cents:121794,document:'000123'}};
  return {};
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=r=>window.__installmentInvoke(r);});
 await page.goto(server.resolvedUrls.local[0]);
 await page.locator('.topbar nav').getByRole('button',{name:'Parcelamentos',exact:true}).click();
 await page.locator('.installment-contract-card').first().waitFor();assert.equal(await page.locator('.installment-contract-card').count(),2);
 const colors=await page.locator('.installment-contract-card').evaluateAll(cards=>cards.map(card=>card.style.getPropertyValue('--installment-accent')));assert.notEqual(colors[0],colors[1]);
 await page.screenshot({path:fileURLToPath(new URL('../audit/installment-history-cards.png',import.meta.url))});
 await page.locator('.installment-contract-card').first().click();await page.getByText('Janeiro · Banco exemplo',{exact:false}).waitFor();await page.getByText('Fevereiro · Banco exemplo',{exact:false}).waitFor();assert.equal(await page.getByRole('button',{name:'Abrir pagamento',exact:false}).count(),2);
 await page.screenshot({path:fileURLToPath(new URL('../audit/installment-history-details.png',import.meta.url))});
 await page.getByLabel('Buscar parcelamento por nota ou fornecedor').fill('antigo');await page.getByRole('button',{name:/NF 999/}).click();await page.getByText('Sem registro identificado',{exact:true}).first().waitFor();assert.equal(await page.getByText('Sem registro identificado',{exact:true}).count(),2);
 await page.locator('.topbar nav').getByRole('button',{name:'Configurações',exact:true}).click();await page.locator('.connections-grid input[type=password]').nth(1).fill('fixture-only');
 await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();await page.getByRole('button',{name:/Novo pagamento/}).first().click();
 const payment=page.getByRole('dialog',{name:'Novo pagamento',exact:true});
 const step=async index=>{await page.waitForFunction(i=>document.querySelector('.payment-wheel-progress>div>span')?.textContent===`ETAPA ${i+1} DE 8`,index);await page.waitForTimeout(160);};
 const next=async index=>{await payment.getByRole('button',{name:'Continuar',exact:true}).click();await step(index);};
 await step(0);await payment.locator('input[name=date]').fill('31/01/2026');await next(1);await next(2);await payment.getByPlaceholder('Comece a digitar o fornecedor').fill('Fornecedor teste');await next(3);
 const doc=payment.getByPlaceholder('Número da nota ou boleto');await doc.fill('123');await payment.locator('.document-results button').waitFor();await doc.press('Enter');
 await payment.getByRole('button',{name:'Criar parcelamento',exact:true}).click();
 const dialog=page.getByRole('dialog',{name:'Parcelamento da nota',exact:true});await dialog.waitFor();
 await dialog.getByRole('tab',{name:'Parcelamentos anteriores',exact:true}).click();await dialog.locator('.installment-contract-card').first().waitFor();
 await dialog.locator('.installment-contract-card').first().click();assert.equal(await dialog.getByRole('button',{name:'Usar esta parcela',exact:false}).count(),2);
 await dialog.getByRole('button',{name:'Usar esta parcela',exact:false}).first().click();
 await dialog.getByRole('region',{name:'Confirmar vínculo da parcela',exact:true}).waitFor();
 assert.equal(await page.locator('.payment-card').getAttribute('data-installment'),'false');assert.equal(saveCalls,0);
 await dialog.getByRole('button',{name:'Confirmar vínculo com fornecedor diferente',exact:true}).click();
 assert.equal(await dialog.count(),0);assert.equal(await payment.locator('.payment-card').getAttribute('data-installment'),'true');
 assert.equal(saveCalls,0);assert.deepEqual(errors,[]);console.log('PASS selecting existing installment with matching zero-padded number and different supplier requires explicit confirmation, prepares link without creating payments.');
}finally{await browser.close();await server.close();}
