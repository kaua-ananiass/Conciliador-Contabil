import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const server=await createServer({root:fileURLToPath(new URL('.',import.meta.url)),server:{host:'127.0.0.1',port:0,strictPort:false}});await server.listen();
const browser=await chromium.launch({channel:'chrome',headless:true});
try{
 const page=await browser.newPage({viewport:{width:1440,height:1050}}),errors=[],opened=[];
 page.on('pageerror',error=>errors.push(error.message));await page.emulateMedia({reducedMotion:'reduce'});
 const form={payment_date:'2026-11-20',supplier_name:'Fornecedor exemplo',document:'123',description:'Pagamento entre empresas',bank_name:'Banco exemplo',amount:'100,00',reviewed:false,internal_comment:''};
 await page.exposeFunction('__counterpartApi',async({action,payload={}})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Empresa pagadora',external_code:'101'},{id:2,name:'Empresa origem',external_code:'202'}],profiles:{}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:payload.company===1?11:21,name:'Plano exemplo'}];
  if(action==='context')return {workbooks:[{id:payload.company===1?101:201,name:'Novembro',period:'2026-11',mode:'manual'}],accounts:['81','786','789','131'].map(code=>({code,description:'Conta '+code,active:true,verified:true,kind:'analitica'})),banks:[],history_status:{}};
  if(action==='list')return {rows:[{id:payload.company===1?700:900,...form,period:'2026-11',amount_cents:10000}],raw_count:1};
  if(action==='payment'){
   opened.push({...payload});
   if(payload.id===700){assert.equal(payload.company,1);assert.equal(payload._open_origin,true);return {editable:false,redirect:{id:900,company:2,plan:21,workbook:201,company_name:'Empresa origem'}};}
   assert.equal(payload.company,2);assert.equal(payload.plan,21);
   return {id:900,workbook:201,editable:true,revision:1,revisions:{900:1,901:1},form,parts:[{side:'debit',code:'81',amount:'100,00'},{side:'credit',code:'786',amount:'100,00'}]};
  }
  if(action==='identify_payment_bank')return {relation:null,credit:null};
  return {};
 });
 await page.addInitScript(()=>{localStorage.setItem('aden.activeCompany','1');window.__ADEN_TEST_INVOKE=request=>window.__counterpartApi(request);});
 await page.goto(server.resolvedUrls.local[0]);await page.getByRole('dialog',{name:'Boas-vindas ao Conciliador'}).waitFor({state:'detached'});
 await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();
 await page.getByRole('button',{name:'Abrir pagamento 700',exact:true}).click();
 const editor=page.getByRole('dialog',{name:'Editar pagamento',exact:true});await editor.waitFor();
 assert.equal(await editor.getByLabel('Conta da partida 1',{exact:true}).inputValue(),'81');
 assert.equal(await editor.getByLabel('Conta da partida 2',{exact:true}).inputValue(),'786');
 assert.equal(await page.getByRole('button',{name:'Trocar empresa: Empresa origem'}).count(),1);
 assert.deepEqual(opened.map(request=>[request.company,request.plan,request.id]),[[1,11,700],[2,21,900]]);
 assert.deepEqual(errors,[]);
 console.log('PASS Counterpart arrow opens original payment in its company and plan without creating or editing records.');
}finally{await browser.close();await server.close();}
