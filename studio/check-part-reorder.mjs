import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('.',import.meta.url));
const server=await createServer({root,server:{host:'127.0.0.1',port:0,strictPort:false}});await server.listen();
const browser=await chromium.launch({channel:'chrome',headless:true});let saved;
try{
 const page=await browser.newPage({viewport:{width:1440,height:1100}}),errors=[];page.on('pageerror',e=>errors.push(e.message));await page.emulateMedia({reducedMotion:'reduce'});
 await page.exposeFunction('__partSortInvoke',async({action,payload:p})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Empresa de teste',external_code:'219'}],profiles:{}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:1,name:'Plano'}];
  if(action==='context')return {workbooks:[{id:1,name:'Dezembro',period:'2026-12',mode:'manual'}],accounts:['81','274','786'].map(code=>({code,description:'Conta '+code,active:true,verified:true,kind:'analitica'})),banks:[],history_status:{}};
  if(action==='list')return {rows:saved?[{id:99,...saved.form,period:'2026-12',payment_date:'2026-12-10',amount_cents:10150}]:[],raw_count:saved?3:0};
  if(['local_suppliers','guia_rules','guia_rule_values'].includes(action))return [];
  if(action==='identify_payment_bank')return {relation:null,credit:'786'};
  if(action==='save_payment'){saved=p;return {id:99};}
  if(action==='payment')return {id:99,editable:true,revision:1,revisions:{99:1},workbook:1,form:saved.form,parts:saved.parts};
  return {};
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=r=>window.__partSortInvoke(r);});await page.goto(server.resolvedUrls.local[0]);
 await page.locator('.topbar nav').getByRole('button',{name:'Lançamentos',exact:true}).click();await page.getByRole('button',{name:/Novo pagamento/}).first().click();
 const payment=page.getByRole('dialog',{name:'Novo pagamento',exact:true});
 const step=async index=>{await page.waitForFunction(i=>document.querySelector('.payment-wheel-progress>div>span')?.textContent===`ETAPA ${i+1} DE 8`,index);await page.waitForTimeout(120);};
 const next=async index=>{await payment.getByRole('button',{name:'Continuar',exact:true}).click();await step(index);};
 await step(0);await next(1);await next(2);await payment.getByPlaceholder('Comece a digitar o fornecedor').fill('Fornecedor de teste');await next(3);await payment.getByPlaceholder('Número da nota ou boleto').fill('123');await next(4);await next(5);await payment.getByPlaceholder('Banco ou origem do pagamento').fill('Banco exemplo');await next(6);await payment.locator('input.money').fill('10150');await next(7);
 await payment.getByLabel('Conta da partida 1',{exact:true}).fill('81');await payment.getByLabel('Conta da partida 2',{exact:true}).fill('786');await payment.getByRole('button',{name:/Adicionar partida/}).click();
 await payment.getByLabel('Conta da partida 3',{exact:true}).fill('274');await payment.getByLabel('Valor da partida 1',{exact:true}).fill('10000');await payment.getByLabel('Valor da partida 3',{exact:true}).fill('150');
 await payment.getByRole('button',{name:'Detalhes da partida 3',exact:true}).click();await payment.getByLabel('Complemento da partida 3',{exact:true}).fill('Juros');await payment.getByLabel('Documento da partida 3',{exact:true}).fill('456');
 const before=await payment.locator('.totals').textContent();
 const source=payment.getByRole('button',{name:'Arrastar partida 3',exact:true}),target=payment.getByRole('button',{name:'Arrastar partida 1',exact:true});await source.scrollIntoViewIfNeeded();
 const from=await source.boundingBox(),to=await target.boundingBox();assert.ok(from&&to);
 await page.screenshot({path:fileURLToPath(new URL('../audit/part-reorder-before.png',import.meta.url))});
 await page.mouse.move(from.x+from.width/2,from.y+from.height/2);await page.mouse.down();await page.mouse.move(to.x+to.width/2,to.y+to.height/2,{steps:12});await page.mouse.up();
 await page.waitForFunction(()=>document.querySelector('[aria-label="Conta da partida 1"]')?.value==='274',{},{timeout:5000});
 assert.equal(await payment.getByLabel('Valor da partida 1',{exact:true}).inputValue(),'1,50');assert.equal(await payment.getByLabel('Complemento da partida 1',{exact:true}).inputValue(),'Juros');assert.equal(await payment.getByLabel('Documento da partida 1',{exact:true}).inputValue(),'456');assert.equal(await payment.getByLabel('Lado da partida 1',{exact:true}).inputValue(),'debit');assert.equal(await payment.locator('.totals').textContent(),before);
 await payment.getByRole('button',{name:'Arrastar partida 1',exact:true}).press('ArrowDown');assert.equal(await payment.getByLabel('Conta da partida 2',{exact:true}).inputValue(),'274');
 await payment.getByRole('button',{name:'Arrastar partida 2',exact:true}).press('ArrowUp');assert.equal(await payment.getByLabel('Conta da partida 1',{exact:true}).inputValue(),'274');
 await page.screenshot({path:fileURLToPath(new URL('../audit/part-reorder.png',import.meta.url))});await payment.locator('button.save').click();await page.locator('[data-payment-id="99"]').waitFor();
 assert.deepEqual(saved.parts.map(part=>part.code),['274','81','786']);assert.equal(saved.parts[0].name,'Juros');assert.equal(saved.parts[0].document,'456');
 await page.locator('[data-payment-id="99"] .table-link').click();const edit=page.getByRole('dialog',{name:'Editar pagamento',exact:true});assert.equal(await edit.getByLabel('Conta da partida 1',{exact:true}).inputValue(),'274');
 assert.deepEqual(errors,[]);console.log('PASS pointer drag and keyboard reorder preserve amounts, debit/credit, details, totals and save order.');
}finally{await browser.close();await server.close();}
