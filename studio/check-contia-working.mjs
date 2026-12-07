import {chromium} from '@playwright/test';
import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
const browser=await chromium.launch({headless:true,channel:'chrome'}),page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
page.on('pageerror',error=>errors.push(error.message));
try{
 await page.route('http://127.0.0.1:1435/working-probe',route=>route.fulfill({contentType:'text/html',body:'<!doctype html><html data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><div id="root"></div><script type="module" src="/qa/contia-working-probe.tsx"></script></body></html>'}));
 await page.addInitScript(()=>{
  window.__ADEN_TEST_INVOKE=async()=>[];
  window.__ADEN_GUIA_TEST=async request=>{
   if(request.action==='status')return {connected:true};
   if(request.action==='models')return {models:[{id:'test',title:'Teste',visibility:'list'}]};
   if(request.action==='chat')return new Promise((resolve,reject)=>{window.finishWork=resolve;window.failWork=()=>reject(Error('Falha simulada de teste'));});
   return {};
  };
 });
 await page.goto('http://127.0.0.1:1435/working-probe');
 const input=page.locator('.imposto-ai-input textarea');await input.waitFor();
 await input.fill('Analise meus pagamentos');await input.press('Enter');
 const work=page.getByRole('status',{name:'Contia trabalhando'});await work.waitFor();await page.waitForTimeout(700);
 assert.equal(await page.locator('.imposto-input-area').isVisible(),false);
 assert.equal(await page.getByRole('log').count(),0);
 assert.equal(await page.locator('.contia-working-character .contia-mascot').count(),1);
 assert.ok((await page.locator('.contia-working-character .contia-mascot').boundingBox()).width>200);
 assert.equal(await page.locator('.contia-working .contia-mascot').getAttribute('data-activity'),'searching');
 await mkdir('../audit/contia-working',{recursive:true});await page.screenshot({path:'../audit/contia-working/consultando.png',fullPage:true});
 await page.evaluate(()=>window.finishWork({message:'Resposta de teste preparada.',proposals:[],errors:[]}));
 await page.locator('.contia-working[data-stage=done]').waitFor();
 await work.waitFor({state:'hidden'});await input.waitFor({state:'visible'});
 await page.getByRole('log').getByText('Resposta de teste preparada.',{exact:true}).last().waitFor();
 await page.waitForTimeout(700);await page.screenshot({path:'../audit/contia-working/resposta.png',fullPage:true});
 await input.fill('Tente novamente');await input.press('Enter');await work.waitFor();
 await page.setViewportSize({width:390,height:844});await page.waitForTimeout(400);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
 await page.evaluate(()=>window.failWork());await work.waitFor({state:'hidden'});await input.waitFor({state:'visible'});
 await page.getByRole('alert').filter({hasText:'Falha simulada de teste'}).waitFor();assert.equal(await input.inputValue(),'Tente novamente');
 assert.deepEqual(errors,[]);console.log('PASS working presentation, large avatar, hidden chat, successful return, error recovery and mobile');
}finally{await browser.close();}
