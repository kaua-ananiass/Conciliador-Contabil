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
 await page.exposeFunction('__installmentInvoke',async({action,payload:p})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Empresa de teste',external_code:'219'}],profiles:{fiscal:settings,contabil:settings}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:1,name:'Plano'}];
  if(action==='context')return {workbooks:[{id:1,name:'Janeiro',period:'2026-01',mode:'manual'}],accounts:['81','786'].map(code=>({code,description:'Conta '+code,active:true,verified:true,kind:'analitica'})),banks:[],history_status:{}};
  if(action==='list')return {rows:saved?[{id:99,...saved.form,period:'2026-01',payment_date:'2026-01-31',amount_cents:30449,installment:{id:77,number:3,total:4}}]:[],raw_count:saved?2:0};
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
  if(action==='payment')return {id:99,editable:true,revision:1,revisions:{99:1},workbook:1,form:saved.form,parts:saved.parts,installment:{id:77,number:3,total:4,amount_cents:30449,invoice_cents:121794,document:'000123'}};
  return {};
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=r=>window.__installmentInvoke(r);});
 await page.goto(server.resolvedUrls.local[0]);
 await page.locator('.topbar nav').getByRole('button',{name:'Configurações',exact:true}).click();await page.locator('.connections-grid input[type=password]').nth(1).fill('fixture-only');
 await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();await page.getByRole('button',{name:/Novo pagamento/}).first().click();
 const payment=page.getByRole('dialog',{name:'Novo pagamento',exact:true});
 const step=async index=>{await page.waitForFunction(i=>document.querySelector('.payment-wheel-progress>div>span')?.textContent===`ETAPA ${i+1} DE 8`,index);await page.waitForTimeout(160);};
 const next=async index=>{await payment.getByRole('button',{name:'Continuar',exact:true}).click();await step(index);};
 await step(0);await payment.locator('input[name=date]').fill('31/01/2026');await next(1);await next(2);await payment.getByPlaceholder('Comece a digitar o fornecedor').fill('Fornecedor teste');await next(3);
 const doc=payment.getByPlaceholder('Número da nota ou boleto');await doc.fill('123');await payment.locator('.document-results button').waitFor();await doc.press('Enter');
 await payment.getByRole('button',{name:'Criar parcelamento',exact:true}).click();
 const dialog=page.getByRole('dialog',{name:'Parcelamento da nota',exact:true});await dialog.waitFor();await dialog.getByRole('button',{name:'Cancelar',exact:true}).click();assert.equal(saveCalls,0);assert.equal(await payment.locator('.payment-card').getAttribute('data-installment'),'false');
 await payment.getByRole('button',{name:'Criar parcelamento',exact:true}).click();await dialog.getByLabel('Quantidade de parcelas',{exact:true}).fill('4');await dialog.getByLabel('Valor desta parcela',{exact:true}).fill('30449');
 await page.waitForFunction(()=>document.querySelectorAll('.installment-month').length===4&&document.querySelector('.installment-month:last-child>strong')?.textContent.includes('304,47'));
 assert.equal(await dialog.getByLabel('Data prevista da parcela 2',{exact:true}).inputValue(),'2026-02-28');assert.equal(await dialog.getByLabel('Data prevista da parcela 3',{exact:true}).inputValue(),'2026-03-31');
 await dialog.getByRole('button',{name:'Usar parcela 3 de 4 neste pagamento',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('.installment-month.is-current>div>span')?.textContent==='PARCELA 3/4');
 await page.waitForFunction(()=>!document.querySelector('.installment-dialog>footer .primary')?.disabled);
 assert.equal(await dialog.getByLabel('Parcela atual',{exact:true}).inputValue(),'3');
 assert.equal(await dialog.getByLabel('Data prevista da parcela 3',{exact:true}).inputValue(),'2026-01-31');
 assert.equal(await dialog.getByLabel('Data prevista da parcela 1',{exact:true}).inputValue(),'2025-11-30');
 assert.equal(await dialog.getByText('Parcela anterior · sem pagamento registrado',{exact:true}).count(),2);
 assert.equal(saveCalls,0);
 await mkdir(new URL('../audit/',import.meta.url),{recursive:true});await page.screenshot({path:new URL('../audit/studio-installments-preview.png',import.meta.url).pathname.replace(/^\/([A-Z]:)/,'$1')});
 await dialog.getByRole('button',{name:'Aplicar parcelamento',exact:true}).click();assert.equal(saveCalls,0);await step(3);assert.equal(await payment.locator('.payment-card').getAttribute('data-installment'),'true');
 await next(4);assert.match(await payment.getByPlaceholder('Ex.: Parcela 1/3').inputValue(),/Parcelamento 3\/4/);await next(5);await payment.getByPlaceholder('Banco ou origem do pagamento').fill('Banco exemplo');await next(6);assert.equal(await payment.locator('input.money').inputValue(),'304,49');await next(7);
 await payment.getByText('Pagamento parcelado · 3/4',{exact:true}).waitFor();await payment.getByLabel('Conta da partida 1',{exact:true}).fill('81');await page.waitForFunction(()=>document.querySelector('[aria-label="Conta da partida 2"]').value==='786');
 await page.screenshot({path:new URL('../audit/studio-installments-classification.png',import.meta.url).pathname.replace(/^\/([A-Z]:)/,'$1')});
 await payment.locator('button.save').click();await page.locator('.installment-payment[data-payment-id="99"]').waitFor();assert.equal(saveCalls,1);assert.equal(saved.installment.total,4);assert.equal(saved.installment.current,3);assert.equal(saved.installment.boleto_cents,30449);assert.equal(saved.installment.amounts.reduce((a,b)=>a+b,0),121794);
 await page.locator('.installment-payment .table-link').click();const edit=page.getByRole('dialog',{name:'Editar pagamento',exact:true});await edit.getByText('Pagamento parcelado · 3/4',{exact:true}).waitFor();await edit.getByRole('button',{name:'Revisar parcelas',exact:true}).click();await dialog.getByRole('button',{name:'Usar parcela selecionada'}).waitFor();assert.equal(await dialog.locator('.installment-month').count(),4);
 assert.deepEqual(errors,[]);console.log('PASS installment preview, cent balance, monthly dates, cancel, classification, save payload, list badge and existing-contract reopening.');
}finally{await browser.close();await server.close();}
