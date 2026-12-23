import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const dialogModule='\0transfer-test-dialog';
const server=await createServer({root:fileURLToPath(new URL('.',import.meta.url)),server:{host:'127.0.0.1',port:0,strictPort:false},plugins:[{name:'transfer-test-dialog',enforce:'pre',resolveId(id){if(id==='@tauri-apps/plugin-dialog')return dialogModule;},load(id){if(id===dialogModule)return `export const open=options=>window.__transferDialog({action:'open',options});export const save=options=>window.__transferDialog({action:'save',options});export const confirm=(message,options)=>window.__transferDialog({action:'confirm',message,options});`;}}]});
await server.listen();const browser=await chromium.launch({channel:'chrome',headless:true});
try{
 const page=await browser.newPage({viewport:{width:1600,height:1000}}),calls=[],dialogs=[],errors=[];
 let imported=false,importCount=0;page.on('pageerror',e=>errors.push(e.message));await page.emulateMedia({reducedMotion:'reduce'});
 await page.exposeFunction('__transferDialog',async request=>{dialogs.push(request);return request.action==='confirm'?true:request.action==='open'?'incoming.conciliador':request.options.filters[0].extensions[0]==='xlsx'?'outgoing.xlsx':'outgoing.conciliador';});
 await page.exposeFunction('__transferApi',async({action,payload={}})=>{
  calls.push({action,payload});
  if(action==='bootstrap')return {companies:imported?[{id:7,name:'Empresa importada',external_code:'101'}]:[],profiles:{}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:22,name:'Plano transferido'}];
  if(action==='context')return {workbooks:[{id:33,name:'Outubro',period:'2026-10',mode:'manual'}],accounts:[],banks:[],history_status:{}};
  if(action==='list')return {rows:[{id:900,revision:1,reviewed:false,period:'2026-10',payment_date:'2026-10-14',supplier_name:'Fornecedor importado',document:'123',bank_name:'Banco exemplo',amount_cents:10150},...(importCount>1?[{id:901,revision:1,reviewed:false,period:'2026-11',payment_date:'2026-11-14',supplier_name:'Fornecedor de novembro',document:'456',bank_name:'Banco exemplo',amount_cents:10000}]:[])],raw_count:importCount>1?6:3};
  if(action==='payment_transfer_preview'){assert.equal(payload.path,'incoming.conciliador');return {digest:'preview-checked',companies:['Empresa importada'],supplier:'Fornecedor importado',document:'123',period:'2026-10',periods:importCount?['2026-10','2026-11']:['2026-10'],payments:importCount?2:1,parts:importCount?6:3,accounts:3,installments:0};}
  if(action==='payment_transfer_import'){assert.equal(payload.digest,'preview-checked');imported=true;importCount++;return {id:900,company:7,plan:22,workbook:33,parts:importCount>1?6:3,payments:importCount>1?2:1};}
  if(action==='payment')return {id:900,workbook:33,revision:1,revisions:{900:1,901:1},editable:true,form:{payment_date:'2026-10-14',supplier_name:'Fornecedor importado',document:'123',description:'',bank_name:'Banco exemplo',amount:'101,50',reviewed:false,internal_comment:''},parts:[{side:'debit',code:'81',amount:'101,50',name:'',document:''},{side:'credit',code:'786',amount:'101,50',name:'',document:''}]};
  if(action==='payment_transfer_export'){if(!payload.range)assert.equal(payload.id,900);assert.equal(payload.company,7);assert.equal(payload.plan,22);assert.equal(payload.path,'outgoing.conciliador');return {parts:3,companies:1};}
  if(action==='payment_export_excel'){assert.equal(payload.range,'year');assert.equal(payload.period,'2026');assert.equal(payload.path,'outgoing.xlsx');return {rows:6};}
  return {};
 });
 await page.addInitScript(()=>{localStorage.removeItem('aden.activeCompany');window.__ADEN_TEST_INVOKE=r=>window.__transferApi(r);});
 await page.goto(server.resolvedUrls.local[0]);await page.getByRole('dialog',{name:'Boas-vindas ao Conciliador'}).waitFor({state:'detached'});
 await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();
 await page.getByRole('button',{name:'Importar lançamento',exact:true}).click();
 await page.getByRole('dialog',{name:'Editar pagamento',exact:true}).waitFor();
 await page.getByRole('button',{name:/Cancelar/}).click();
 await page.getByText('Fornecedor importado',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Exportar lançamento 900',exact:true}).click();
 await page.getByText('Arquivo salvo com 3 partidas e os códigos das contas.',{exact:true}).waitFor();
 assert.deepEqual(calls.filter(c=>c.action.startsWith('payment_transfer')).map(c=>c.action),['payment_transfer_preview','payment_transfer_import','payment_transfer_export']);
 assert.equal(dialogs.find(d=>d.action==='confirm').message.includes('3 partidas'),true);
 for(const selection of [{format:'conciliador',range:'month',period:'2026-10'},{format:'conciliador',range:'year',period:'2026'},{format:'conciliador',range:'all',period:''},{format:'excel',range:'year',period:'2026'}]){
  await page.getByRole('button',{name:'Exportar',exact:true}).click();
  const modal=page.getByRole('dialog',{name:'Exportar lançamentos',exact:true});await modal.waitFor();
  await modal.getByLabel('Período para exportar').selectOption(selection.range);
  if(selection.range==='year')await modal.getByLabel('Ano para exportar').fill(selection.period);
  if(selection.format==='excel')await modal.getByRole('button',{name:/Planilha Excel/}).click();
  if(selection.range==='year'&&selection.format==='conciliador')await page.screenshot({path:'.cache-bulk-export-dialog.png'});
  await modal.getByRole('button',{name:'Gerar arquivo',exact:true}).click();await modal.waitFor({state:'detached'});
  const last=calls.filter(c=>c.action=== (selection.format==='excel'?'payment_export_excel':'payment_transfer_export')).at(-1);
  assert.equal(last.payload.range,selection.range);assert.equal(last.payload.period,selection.period);
 }
 await page.getByRole('button',{name:'Importar lançamento',exact:true}).click();
 await page.getByText('Fornecedor de novembro',{exact:true}).waitFor();
 assert.equal(await page.getByRole('dialog',{name:'Editar pagamento',exact:true}).count(),0);
 assert.equal(dialogs.filter(d=>d.action==='confirm').at(-1).message.includes('2 pagamento(s)'),true);
 assert.deepEqual(errors,[]);await page.screenshot({path:'.cache-payment-transfer.png'});
 console.log('PASS clean import, individual export, monthly/annual/all portable export and annual Excel from the main Export dialog.');
}finally{await browser.close();await server.close();}
