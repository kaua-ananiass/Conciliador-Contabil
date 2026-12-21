import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const server=await createServer({root:fileURLToPath(new URL('.',import.meta.url)),server:{host:'127.0.0.1',port:0}});await server.listen();
const browser=await chromium.launch({channel:'chrome',headless:true});
try{
 const page=await browser.newPage({viewport:{width:1440,height:1050}}),calls=[],errors=[];
 page.on('pageerror',e=>errors.push(e.message));await page.emulateMedia({reducedMotion:'reduce'});
 let reviewed=false,revision=1;
 await page.exposeFunction('__reviewApi',async({action,payload={}})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Empresa exemplo',external_code:'101'}],profiles:{}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:11,name:'Plano exemplo'}];
  if(action==='context')return {workbooks:[{id:101,name:'Novembro',period:'2026-11',mode:'manual'}],accounts:[],banks:[],history_status:{}};
  if(action==='list')return {rows:[{id:700,revision,reviewed,period:'2026-11',payment_date:'2026-11-20',supplier_name:'Fornecedor exemplo',document:'123',bank_name:'Banco exemplo',amount_cents:10000}],raw_count:1};
  if(action==='payment_review'){
   calls.push(payload);assert.equal(payload.id,700);assert.equal(payload.company,1);assert.equal(payload.plan,11);assert.equal(payload.revision,revision);
   reviewed=payload.reviewed;revision++;return {ids:[700],reviewed,revisions:{700:revision}};
  }
  return {};
 });
 await page.addInitScript(()=>{localStorage.setItem('aden.activeCompany','1');window.__ADEN_TEST_INVOKE=r=>window.__reviewApi(r);});
 await page.goto(server.resolvedUrls.local[0]);await page.getByRole('dialog',{name:'Boas-vindas ao Conciliador'}).waitFor({state:'detached'});
 await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();
 await page.getByRole('button',{name:'Conferir pagamento 700',exact:true}).click();
 const done=page.getByRole('button',{name:'Marcar para revisar pagamento 700',exact:true});
 await done.waitFor();assert.equal(await done.getAttribute('aria-pressed'),'true');
 assert.equal(await page.locator('tr.reviewed-payment[data-payment-id="700"]').count(),1);
 assert.equal(await done.evaluate(el=>getComputedStyle(el).color),'rgb(6, 61, 42)');
 await page.screenshot({path:'.cache-review-green.png'});
 await page.reload();await page.getByRole('dialog',{name:'Boas-vindas ao Conciliador'}).waitFor({state:'detached'});
 await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();
 await page.getByRole('button',{name:'Marcar para revisar pagamento 700',exact:true}).click();
 await page.getByRole('button',{name:'Conferir pagamento 700',exact:true}).waitFor();
 assert.equal(await page.locator('tr.reviewed-payment').count(),0);
 assert.deepEqual(calls.map(c=>[c.reviewed,c.revision]),[[true,1],[false,2]]);assert.deepEqual(errors,[]);
 console.log('PASS review button saves, highlights green, persists after reload and returns to review.');
}finally{await browser.close();await server.close();}
