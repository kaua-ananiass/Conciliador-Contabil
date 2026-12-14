import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('.',import.meta.url));
const server=await createServer({root,server:{host:'127.0.0.1',port:0,strictPort:false}});await server.listen();
const browser=await chromium.launch({channel:'chrome',headless:true});
const calls=[];let releaseOld,signalOld;const oldStarted=new Promise(resolve=>{signalOld=resolve;});
try{
 const page=await browser.newPage({viewport:{width:1400,height:1050}}),errors=[];page.on('pageerror',e=>errors.push(e.message));await page.emulateMedia({reducedMotion:'reduce'});
 const settings={host:'fixture.invalid',port:5432,dbname:'fixture',user:'fixture',sslmode:'prefer'};
 await page.exposeFunction('__fiscalLiveInvoke',async({action,payload:p})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Empresa teste',external_code:'219'}],profiles:{fiscal:settings,contabil:settings}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:1,name:'Plano'}];
  if(action==='context')return {workbooks:[{id:1,name:'Dezembro',period:'2026-12',mode:'manual'}],accounts:[{code:'81',description:'Fornecedor',active:true,verified:true,kind:'analitica'}],banks:[],history_status:{}};
  if(action==='list')return {rows:[],raw_count:0};
  if(['local_suppliers','guia_rules','guia_rule_values'].includes(action))return [];
  if(action==='fiscal'){
   calls.push(p);const query=p.supplier_name||p.document;
   if(query==='antigo'){signalOld();await new Promise(resolve=>{releaseOld=resolve;});}
   if(query==='erro')throw Error('Falha de consulta simulada.');
   return {total_count:101,has_more:!p.offset,notes:[{record_key:query+':'+(p.offset||0),number:p.offset?'000124':'000123',supplier:query==='novo'?'Fornecedor novo':query==='antigo'?'Fornecedor antigo':'FORNECEDOR EXEMPLO DISTRIBUIDORA',source:'Entrada',amount_cents:2650390,cancelled:'N'}]};
  }
  return {};
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=r=>window.__fiscalLiveInvoke(r);});
 await page.goto(server.resolvedUrls.local[0]);await page.locator('.topbar nav').getByRole('button',{name:'Configurações',exact:true}).click();await page.locator('.connections-grid input[type=password]').nth(1).fill('fixture-only');
 await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();await page.getByRole('button',{name:/Novo pagamento/}).first().click();
 const payment=page.getByRole('dialog',{name:'Novo pagamento',exact:true});
 for(let i=0;i<2;i++){await page.waitForFunction(index=>document.querySelector('.payment-wheel-progress>div>span')?.textContent===`ETAPA ${index+1} DE 8`,i);await payment.getByRole('button',{name:'Continuar',exact:true}).click();}
 await payment.getByRole('button',{name:'Pesquisar notas por fornecedor',exact:true}).click();
 const modal=page.getByRole('dialog',{name:'Pesquisar no Fiscal',exact:true}),input=modal.getByPlaceholder('Parte do nome do fornecedor');
 await input.pressSequentially('nexta',{delay:35});await modal.locator('.fiscal-results tbody tr').waitFor();
 assert.equal(calls.length,1,'Rapid typing must produce a single debounced query');assert.equal(calls[0].supplier_name,'nexta');
 await input.fill('antigo');await oldStarted;await modal.getByRole('status').waitFor();
 await input.fill('novo');await modal.getByText('Fornecedor novo',{exact:true}).waitFor();releaseOld();await page.waitForTimeout(100);assert.equal(await modal.getByText('Fornecedor antigo',{exact:true}).count(),0);
 await input.fill('erro');await modal.getByRole('alert').waitFor();
 await input.fill('nexta');await modal.locator('.fiscal-results tbody tr').waitFor();
 await modal.getByRole('button',{name:'Próxima',exact:true}).click();await modal.getByText('000124',{exact:true}).waitFor();assert.equal(calls.at(-1).offset,100);
 await modal.getByRole('combobox',{name:'Tipo de pesquisa fiscal'}).selectOption('number');const number=modal.getByPlaceholder('Número da nota',{exact:true});await number.fill('456');const before=calls.length;await number.press('Enter');await modal.locator('.fiscal-results tbody tr').waitFor();await page.waitForTimeout(500);assert.equal(calls.length,before+1,'Enter must cancel the queued automatic request');assert.equal(calls.at(-1).document,'456');
 await modal.getByRole('combobox',{name:'Tipo de pesquisa fiscal'}).selectOption('name');
 await modal.getByPlaceholder('Parte do nome do fornecedor').fill('America');
 await modal.locator('.fiscal-results tbody tr').waitFor();
 await modal.getByRole('button',{name:'Selecionar nota 000123',exact:true}).click();
 await modal.getByRole('button',{name:'Aplicar seleção',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('.payment-wheel-progress>div>span')?.textContent==='ETAPA 4 DE 8');
 const selectedDocument=payment.getByPlaceholder('Número da nota ou boleto');
 assert.equal(await selectedDocument.inputValue(),'000123','Choosing a note by supplier name must display its number in the document step');
 await page.waitForTimeout(450);
 assert.equal(await payment.locator('.document-results').count(),0,'The already selected invoice must not reopen its suggestions');
 await payment.getByRole('button',{name:'Continuar',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('.payment-wheel-progress>div>span')?.textContent==='ETAPA 5 DE 8');
 assert.deepEqual(errors,[]);console.log('PASS live supplier search, debounce, stale replies, errors, pagination, manual Enter and note selection.');
}finally{releaseOld?.();await browser.close();await server.close();}
