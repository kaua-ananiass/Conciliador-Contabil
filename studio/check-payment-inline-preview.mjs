import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const server=await createServer({root:fileURLToPath(new URL('.',import.meta.url)),server:{host:'127.0.0.1',port:0,strictPort:false}});await server.listen();
const browser=await chromium.launch({channel:'chrome',headless:true});let applied=0,queries=0;
try{
 const page=await browser.newPage({viewport:{width:1440,height:1050}}),errors=[];page.on('pageerror',error=>errors.push(error.message));await page.emulateMedia({reducedMotion:'reduce'});
 const form={payment_date:'2026-11-20',supplier_name:'Fornecedor teste',document:'123 / 456',bank_name:'Banco do Brasil - 0001-X - Posto Empresa Beta',amount:'101,50',description:'Pagamento múltiplo'};
 const parts=[{side:'debit',code:'81',amount:'100,00',document:'123'},{side:'debit',code:'274',amount:'1,50',document:'456'},{side:'credit',code:'297',amount:'101,50',document:'123 / 456'}];
 const proposal={id:'proposal-test',kind:'payment_update',status:'pending',data:{count:1,skipped:[],items:[{id:12,before:{form,parts},after:{form,parts:parts.map(part=>part.side==='credit'?{...part,code:'786'}:part)}}]}};
 await page.exposeFunction('__updateApi',async({action})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Posto de teste',external_code:'292'}],profiles:{}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:1,name:'Plano'}];
  if(action==='context')return {workbooks:[{id:1,name:'Baixa de Notas - 11/2026',period:'2026-11',mode:'manual'}],accounts:['81','274','297','786'].map(code=>({code,description:'Conta '+code,active:true,verified:true,kind:'analitica'})),banks:[],history_status:{}};
  if(action==='list')return {rows:[{id:12,payment_date:'2026-11-20',period:'2026-11',supplier_name:'Fornecedor teste',document:'123',bank_name:'Banco exemplo',amount_cents:10150,reviewed:false}],raw_count:3};
  if(action==='payment_preview'){queries++;return {form,parts};}
  if(action==='guia_rules')return [];
  if(action==='guia_apply'){applied++;return {kind:'payment_update',company:1,plan:1,count:1,ids:[12],id:12};}
  return {};
 });
 await page.exposeFunction('__updateChat',async request=>{
  if(request.action==='status')return {connected:true,email:'example@example.com'};
  if(request.action==='models')return {models:[{slug:'example-model',title:'Modelo de teste',visibility:'list'}]};
  if(request.action==='chat')return {message:'Preparei a troca do crédito 297 por 786. Confira a prévia antes de aplicar.',proposals:[proposal],errors:[]};
  return {};
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=request=>window.__updateApi(request);window.__ADEN_GUIA_TEST=request=>window.__updateChat(request);});
 await page.goto(server.resolvedUrls.local[0]);await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();
 assert.equal(queries,0);
 const toggle=page.getByRole('button',{name:'Ver lançamentos contábeis do pagamento 12',exact:true});await toggle.click();
 const preview=page.getByRole('region',{name:'Lançamentos contábeis do pagamento 12',exact:true});await preview.getByText('Conta 297',{exact:true}).waitFor();
 assert.equal(queries,1);assert.equal(await preview.locator('tbody tr').count(),3);
 await preview.getByText('Total débitos',{exact:false}).waitFor();await preview.getByText('Total créditos',{exact:false}).waitFor();
 assert.equal(await page.getByRole('dialog').count(),0);assert.equal(applied,0);
 await page.screenshot({path:fileURLToPath(new URL('../audit/payment-inline-preview.png',import.meta.url))});
 await page.getByRole('button',{name:'Ocultar lançamentos contábeis do pagamento 12',exact:true}).click();assert.equal(await preview.count(),0);
 assert.deepEqual(errors,[]);console.log('PASS inline accounting preview expands, shows all multiple parts and totals, collapses, and never opens or writes payment.');
}finally{await browser.close();await server.close();}
