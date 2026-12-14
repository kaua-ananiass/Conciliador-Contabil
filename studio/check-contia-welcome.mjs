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
  if(action==='bootstrap'){await new Promise(resolve=>setTimeout(resolve,2600));return {companies:[{id:1,name:'Posto de teste',external_code:'292'}],profiles:{}};}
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
 await page.emulateMedia({reducedMotion:'no-preference'});await page.goto(server.resolvedUrls.local[0]);
 const welcome=page.getByRole('dialog',{name:'Boas-vindas ao Conciliador',exact:true});await welcome.waitFor();
 await welcome.getByRole('heading',{name:'Conciliador Contábil',exact:true}).waitFor();
 assert.equal(await welcome.locator('button').count(),0);assert.equal(await welcome.locator('.contia-writing').count(),1);
 await page.getByRole('progressbar',{name:'Carregando o Conciliador'}).waitFor();
 assert.ok((await page.locator('.contia-welcome-character').boundingBox()).width>=300,'Loading mascot should be noticeably larger');
 await page.waitForTimeout(1900);assert.equal(await welcome.count(),1,'Intro must stay open while app data loads');
 assert.equal(await page.getByRole('progressbar').getAttribute('aria-valuenow'),null);
 await page.waitForFunction(()=>document.documentElement.dataset.contiaFlight==='true');
 const source=page.locator('.contia-welcome-character');const start=await source.boundingBox();await page.waitForTimeout(350);
 assert.ok(await source.locator('.contia-mascot').evaluate(el=>getComputedStyle(el).transform.startsWith('matrix3d')),'Flight should include perspective rotation');const moving=await source.boundingBox();
 assert.ok(Math.abs(start.y-moving.y)>1||Math.abs(start.width-moving.width)>1,'Contia must move or resize toward its home position');
 await page.screenshot({path:fileURLToPath(new URL('../audit/contia-welcome-transition.png',import.meta.url))});
 await welcome.waitFor({state:'detached',timeout:7000});
 assert.equal(await page.locator('.contia-welcome-identity>.contia-mascot').isVisible(),true);
 assert.equal(await page.locator('.app').getAttribute('data-welcome'),'revealed');
 await page.getByRole('button',{name:'Lançamentos',exact:true}).click();assert.equal(await welcome.count(),0);
 await page.reload();await welcome.waitFor();await page.waitForTimeout(2800);await page.keyboard.press('Escape');await welcome.waitFor({state:'detached'});
 assert.deepEqual(errors,[]);console.log('PASS Contia animated welcome, skip, automatic dismissal and no replay on tab navigation.');
}finally{await browser.close();await server.close();}
