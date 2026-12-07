import {chromium} from '@playwright/test';
import assert from 'node:assert/strict';
const browser=await chromium.launch({channel:'chrome',headless:true});
const page=await browser.newPage({viewport:{width:1400,height:1050}});
let saved=null;const errors=[];page.on('pageerror',e=>errors.push(e.message));
try{
 await page.exposeFunction('__invokeTest',async({action,payload:p})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Empresa',external_code:'101'}],profiles:{}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:1,name:'Plano'}];
  if(action==='context')return {workbooks:[{id:1,name:'Novembro',period:'2026-11',mode:'manual'}],accounts:['81','131'].map(code=>({code,description:'Conta '+code,active:true,verified:true,kind:'analitica'})),banks:[],history_status:{}};
  if(action==='list')return {rows:saved?[{id:99,...saved.form,period:'2026-11',supplier_name:saved.form.supplier_name,amount_cents:10150}]:[],raw_count:saved?2:0};
  if(['local_suppliers','guia_rule_values'].includes(action))return [];
  if(action==='identify_payment_bank')return {relation:null,credit:'131'};
  if(action==='save_payment'){saved=p;return {id:99};}
  throw Error('Unexpected '+action);
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=r=>window.__invokeTest(r);const original=Element.prototype.scrollIntoView;Element.prototype.scrollIntoView=function(options){window.__scrolledPayment=this.dataset.paymentId;return original.call(this,options);};});
 await page.goto('http://127.0.0.1:1435');

 await page.locator('.topbar nav').getByRole('button',{name:'Lan\u00e7amentos',exact:true}).click();
 await page.getByRole('button',{name:/Novo pagamento/}).first().click();
 const dialog=page.getByRole('dialog',{name:'Novo pagamento',exact:true});await dialog.waitFor();
 const step=async index=>{await page.waitForFunction(i=>document.querySelector('.payment-wheel-progress>div>span')?.textContent===`ETAPA ${i+1} DE 8`,index);await page.waitForTimeout(650);};
 const next=async index=>{await dialog.getByRole('button',{name:'Continuar',exact:true}).click({timeout:5000});await step(index);};
 await step(0);
 assert.equal(await dialog.getByRole('button',{name:'Salvar',exact:false}).count(),0);
 assert.equal(await dialog.locator('.classification').count(),0);
 const dateFont=await dialog.locator('input[name=date]').evaluate(el=>getComputedStyle(el).fontSize);assert.ok(parseFloat(dateFont)>=18);assert.equal(await dialog.locator('input[name=date]').getAttribute('autocomplete'),'off');
 await dialog.locator('input[name=date]').fill('31/02/2026');assert.equal(await dialog.locator('input[name=date]').evaluate(el=>getComputedStyle(el).fontSize),dateFont);await dialog.getByRole('button',{name:'Continuar',exact:true}).click();await dialog.getByRole('alert').waitFor();
 assert.match(await dialog.locator('.payment-wheel-progress>div>span').textContent(),/1 DE 8/);
 await dialog.locator('input[name=date]').fill('29/11/2026');await next(1);
 assert.equal(await dialog.locator('.field input').inputValue(),'Empresa');assert.equal(await dialog.locator('.field input').evaluate(el=>document.activeElement===el),true);
 await page.keyboard.press('Enter');await page.keyboard.type('Fornecedor etapas',{delay:0});await step(2);const supplier=dialog.getByPlaceholder('Comece a digitar o fornecedor');assert.equal(await supplier.inputValue(),'Fornecedor etapas');
 await dialog.getByRole('button',{name:'Fechar lan\u00e7amento',exact:true}).click();await page.getByRole('dialog',{name:'Sair sem salvar?',exact:true}).waitFor();await page.getByRole('button',{name:'Continuar editando',exact:true}).click();assert.equal(await supplier.inputValue(),'Fornecedor etapas');
 await next(3);await dialog.getByPlaceholder('N\u00famero da nota ou boleto').fill('5892');await dialog.getByPlaceholder('N\u00famero da nota ou boleto').press('Enter');await page.keyboard.type('Parcela 1/3',{delay:0});await step(4);assert.equal(await dialog.getByPlaceholder('Ex.: Parcela 1/3').inputValue(),'Parcela 1/3');
 await page.mouse.move(70,450);await page.mouse.wheel(0,120);await step(5);await dialog.getByPlaceholder('Banco ou origem do pagamento').fill('Banco teste');await next(6);
 await dialog.getByRole('button',{name:'Continuar',exact:true}).click();await dialog.getByRole('alert').waitFor();assert.match(await dialog.locator('.payment-wheel-progress>div>span').textContent(),/7 DE 8/);
 await dialog.locator('input.money').fill('10150');await dialog.locator('input.money').press('Enter');await step(7);
 assert.equal(saved,null);await dialog.locator('.classification').waitFor();await dialog.locator('.history-preview').waitFor();assert.match(await dialog.locator('.history-preview').textContent(),/5892.*Fornecedor etapas/);
 await page.waitForFunction(()=>document.querySelector('[aria-label="Conta da partida 2"]').value==='131');
 await dialog.getByRole('button',{name:'Voltar',exact:true}).click();await step(6);assert.equal(await dialog.locator('input.money').inputValue(),'101,50');
 await dialog.getByRole('button',{name:'Voltar',exact:true}).click();await step(5);assert.equal(await dialog.getByPlaceholder('Banco ou origem do pagamento').inputValue(),'Banco teste');
 await page.setViewportSize({width:1366,height:768});const bounds=await dialog.boundingBox();assert.ok(Math.abs(bounds.y)<1&&Math.abs(bounds.height-768)<1&&Math.abs(bounds.width-1366)<1);
 await page.screenshot({path:'../audit/payment-step-field.png',fullPage:false});
 await next(6);await next(7);assert.equal(saved,null);
 await dialog.getByLabel('Conta da partida 1',{exact:true}).fill('81');
 await dialog.getByRole('button',{name:'Adicionar partida',exact:false}).click();await dialog.getByLabel('Conta da partida 3',{exact:true}).waitFor();await dialog.getByLabel('Excluir partida 3',{exact:true}).click();
 const sizing=await dialog.locator('.payment-final').evaluate(el=>{const input=el.querySelector('.part-row input'),total=el.querySelector('.totals strong');return {inputHeight:input.getBoundingClientRect().height,inputFont:parseFloat(getComputedStyle(input).fontSize),totalFont:parseFloat(getComputedStyle(total).fontSize)};});
 assert.ok(sizing.inputHeight>=44&&sizing.inputFont>=14);assert.ok(sizing.totalFont>=24&&sizing.totalFont>sizing.inputFont+8);
 await page.screenshot({path:'../audit/payment-step-classification.png',fullPage:false});
 await dialog.locator('button.save').click();await page.locator('[data-payment-id="99"].saved-payment').waitFor();assert.equal(saved.form.supplier_name,'Fornecedor etapas');assert.equal(saved.form.document,'5892');assert.equal(saved.form.amount,'101,50');assert.equal(saved.form.description,'Parcela 1/3');assert.equal(saved.parts.length,2);
 await page.emulateMedia({reducedMotion:'reduce'});await page.getByRole('button',{name:/Novo pagamento/}).first().click();await step(0);await next(1);
 assert.deepEqual(errors,[]);console.log('PASS stable date font, immediate typing after Enter, fullscreen wheel, validation, draft and save');
}finally{await browser.close();}
