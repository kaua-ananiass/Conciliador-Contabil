import {chromium} from '@playwright/test';
import {spawn} from 'node:child_process';
import {mkdtemp,mkdir,rm,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {tmpdir} from 'node:os';
import assert from 'node:assert/strict';
import {receiptPdf} from './qa/receipt-fixture.mjs';
const root=path.resolve('..'),python=path.join(root,'.venv/Scripts/python.exe'),data=await mkdtemp(path.join(tmpdir(),'conciliador-guia-'));
const out=path.join(root,'audit/guia-20261201');await mkdir(out,{recursive:true});
function run(args,input){return new Promise((resolve,reject)=>{const p=spawn(python,args,{cwd:root,windowsHide:true,env:{...process.env,PYTHONUTF8:'1',PYTHONPATH:root}});let stdout='',stderr='';p.stdout.on('data',s=>stdout+=s);p.stderr.on('data',s=>stderr+=s);p.on('error',reject);p.on('close',code=>code?reject(Error(stderr||stdout)):resolve(stdout));if(input)p.stdin.write(input);p.stdin.end();});}
async function api(action,payload){const reply=JSON.parse(await run(['-m','aden.desktop_api','--data-dir',data],JSON.stringify({action,payload})));if(!reply.ok)throw Error(reply.error);return reply.data;}

let browser,page;const errors=[];
try{
 await run(['qa/seed_studio.py',data]);
 browser=await chromium.launch({headless:true,channel:'chrome'});page=await browser.newPage({viewport:{width:1440,height:1050}});page.on('pageerror',e=>errors.push(e.message));page.on('dialog',dialog=>dialog.accept());
 await page.route('http://127.0.0.1:1435/rules-probe',route=>route.fulfill({contentType:'text/html',body:'<!doctype html><html data-theme="dark"><head><meta charset="utf-8"></head><body><div id="root"></div><script type="module" src="/qa/rules-workspace-probe.tsx"></script></body></html>'}));
 await page.exposeFunction('__rulesInvoke',request=>api(request.action,request.payload));
 await page.exposeFunction('__rulesChat',async request=>{
  if(request.action==='status')return {connected:true};
  if(request.action==='models')return {models:[{id:'test',title:'Teste',visibility:'list'}]};
  if(request.action==='chat'){
   assert.equal(request.rules_only,true);assert.ok(request.prompt.includes('TELA DE REGRAS'));
   return api('guia_prepare',{company:1,plan:1,rules_only:true,response:JSON.stringify({message:'Preparei a regra solicitada.',actions:[{kind:'rule',data:{contains:'Empresa Alfa',supplier_name:'Fornecedor Contia',debit:'81',credit:'131'}}]})});
  }
  return {};
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=request=>window.__rulesInvoke(request);window.__ADEN_GUIA_TEST=request=>window.__rulesChat(request);});
 await page.goto('http://127.0.0.1:1435/rules-probe');
 await page.getByRole('button',{name:'Nova regra',exact:true}).click();const dialog=page.getByRole('dialog',{name:'Nova regra',exact:true});await dialog.waitFor();
 await dialog.getByLabel('Fornecedor',{exact:true}).fill('Fornecedor Manual');await dialog.getByLabel('Conta d\u00e9bito',{exact:true}).fill('81');
 await dialog.getByRole('button',{name:'Salvar regra',exact:true}).click();await dialog.waitFor({state:'hidden'});
 await page.locator('.rule-card').filter({hasText:'Fornecedor Manual'}).waitFor();assert.equal((await api('guia_rules',{company:1,plan:1})).length,1);
 await page.getByRole('switch').first().click();await page.locator('.rule-card[data-active=false]').waitFor();assert.equal((await api('guia_rules',{company:1,plan:1}))[0].active,false);
 await page.locator('.rule-card[data-active=false]').waitFor();await page.getByRole('button',{name:'Ativas',exact:true}).click();await page.waitForFunction(()=>document.querySelectorAll('.rule-card').length===0);
 await page.getByRole('button',{name:'Todas',exact:true}).click();await page.getByRole('button',{name:/Editar regra/}).first().click();
 const edit=page.getByRole('dialog',{name:'Editar regra',exact:true});await edit.getByLabel('Conta cr\u00e9dito',{exact:true}).fill('131');await edit.getByRole('button',{name:'Salvar regra',exact:true}).click();await edit.waitFor({state:'hidden'});
 assert.equal((await api('guia_rules',{company:1,plan:1}))[0].credit,'131');
 const input=page.locator('.rules-contia .imposto-ai-input textarea');await input.fill('Adicione a regra para fornecedor Contia, Empresa Alfa, debito 81 e credito 131');await input.press('Enter');
 await page.locator('.rule-card').filter({hasText:'Fornecedor Contia'}).waitFor();assert.equal((await api('guia_rules',{company:1,plan:1})).length,2);
 await page.waitForTimeout(1000);await page.screenshot({path:path.join(out,'regras-contia.png'),fullPage:true});
 await page.getByRole('textbox',{name:'Buscar regra'}).fill('Manual');assert.equal(await page.locator('.rule-card').count(),1);
 await page.getByRole('button',{name:/Excluir regra/}).first().click();await page.locator('.rule-card').waitFor({state:'hidden'});assert.equal((await api('guia_rules',{company:1,plan:1})).length,1);

 for(let i=1;i<=6;i++)await api('guia_rule_save',{company:1,plan:1,data:{contains:'Banco exemplo '+i,supplier_name:'Fornecedor exemplo '+i,debit:'81',credit:'131'}});
 await page.reload();await page.waitForFunction(()=>document.querySelectorAll('.rule-card').length===2);
 const layout=await page.locator('.rules-layout').evaluate(el=>{const library=el.querySelector('.rules-library').getBoundingClientRect(),chat=el.querySelector('.rules-contia').getBoundingClientRect(),list=el.querySelector('.rules-list');return {library:library.width,chat:chat.width,scroll:list.scrollHeight>list.clientHeight};});
 assert.ok(layout.chat>layout.library*1.5);assert.equal(layout.scroll,false);
 const firstPageLabel=await page.locator('.rule-card').first().getAttribute('aria-label');
 await page.getByRole('button',{name:'Pr\u00f3xima',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('.rules-page-viewport')?.getAttribute('aria-busy')==='true');
 assert.equal(await page.getByRole('button',{name:'Anterior',exact:true}).isDisabled(),true);
 await page.waitForFunction(()=>document.querySelector('.rules-page-viewport')?.getAttribute('aria-busy')==='false');
 assert.notEqual(await page.locator('.rule-card').first().getAttribute('aria-label'),firstPageLabel);

 await page.getByRole('button',{name:'Anterior',exact:true}).click();await page.waitForFunction(()=>document.querySelectorAll('.rule-card').length===2);
 const cards=page.locator('.rule-card');const positions=await cards.evaluateAll(items=>items.map(el=>({x:el.getBoundingClientRect().x,y:el.getBoundingClientRect().y})));
 assert.ok(positions[1].x>positions[0].x&&Math.abs(positions[1].y-positions[0].y)<2);
 await page.waitForTimeout(700);await page.screenshot({path:path.join(out,'regras-cards-frente.png'),fullPage:true});
 const one=cards.first();await one.getByRole('button',{name:/Ver regra completa/}).click();
 assert.equal(await one.getAttribute('data-flipped'),'true');await page.waitForTimeout(700);
 assert.equal(await one.getByRole('button',{name:/Ver regra completa/}).count(),0);
 await one.getByRole('button',{name:/Voltar ao resumo/}).waitFor();
 await page.screenshot({path:path.join(out,'regras-cards-verso.png'),fullPage:true});
 await one.getByRole('button',{name:/Voltar ao resumo/}).click();assert.equal(await one.getAttribute('data-flipped'),'false');
 await page.setViewportSize({width:920,height:850});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
 assert.deepEqual(errors,[]);console.log('PASS rule create/edit/pause/filter/delete and automatic Contia rule with real temporary database');
}finally{await browser?.close();}
