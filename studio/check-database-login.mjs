import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';

const root=fileURLToPath(new URL('.',import.meta.url));
const server=await createServer({root,server:{host:'127.0.0.1',port:0,strictPort:false}});
await server.listen();
const browser=await chromium.launch({channel:'chrome',headless:true});
const saved={},settings={host:'fixture.invalid',port:5432,dbname:'fixture',user:'fixture',sslmode:'prefer'};
let offline=false,defer=false,release;
try{
 const page=await browser.newPage({viewport:{width:1400,height:1050}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.exposeFunction('__databaseLoginInvoke',async({action,payload:p})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Empresa de teste',external_code:'219'}],profiles:{fiscal:settings,contabil:settings},auto_login:{fiscal:!!saved.fiscal,contabil:!!saved.contabil}};
  if(action==='connection_remember'){if(p.enabled){saved[p.kind]={password:p.password};return {enabled:true,connected:true};}delete saved[p.kind];return {enabled:false};}
  if(action==='connection_restore'){const entry=saved[p.kind];const result={enabled:!!entry,connected:!!entry&&!offline,...entry,...(offline?{error:'Falha de conexão de demonstração.'}:{})};if(defer)await new Promise(resolve=>{release=resolve;});return result;}
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:1,name:'Plano'}];
  if(action==='context')return {workbooks:[{id:1,name:'Dezembro',period:'2026-12',mode:'manual'}],accounts:[{code:'81',description:'Fornecedor',active:true,verified:true,kind:'analitica'}],banks:[],history_status:{}};
  if(action==='list')return {rows:[],raw_count:0};
  return {};
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=r=>window.__databaseLoginInvoke(r);});
 const openSettings=async()=>{await page.locator('.topbar nav').getByRole('button',{name:'Configurações',exact:true}).click();await page.locator('.connections-grid').waitFor();};
 await page.goto(server.resolvedUrls.local[0]);await openSettings();
 const fiscal=page.getByRole('switch',{name:'Login automático do Banco Fiscal'}),contabil=page.getByRole('switch',{name:'Login automático do Banco Contábil'});
 assert.equal(await fiscal.isChecked(),false);assert.equal(await fiscal.isDisabled(),true);
 await page.locator('.connections-grid input[type=password]').nth(1).fill('fiscal-dummy-secret');
 await fiscal.check();
 await page.waitForFunction(()=>document.querySelectorAll('.connections-grid [role=switch]')[1]?.checked&&!document.querySelectorAll('.connections-grid [role=switch]')[1]?.disabled);
 assert.equal(saved.fiscal.password,'fiscal-dummy-secret');
 await page.locator('.connections-grid input[type=password]').first().fill('contabil-dummy-secret');await contabil.check();
 await page.getByText('Login automático ativado neste computador.',{exact:true}).waitFor();
 await page.waitForFunction(()=>document.querySelectorAll('.connections-grid [role=switch]')[0]?.checked&&!document.querySelectorAll('.connections-grid [role=switch]')[0]?.disabled);
 await page.reload();await openSettings();
 await page.waitForFunction(()=>[...document.querySelectorAll('.connections-grid input[type=password]')].every(input=>!!input.value));
 assert.equal(await fiscal.isChecked(),true);assert.equal(await contabil.isChecked(),true);
 assert.equal(await page.getByText('Conectado nesta sessão',{exact:true}).count(),2);
 assert.equal(await page.locator('.connections-grid input[type=password]').nth(1).inputValue(),'fiscal-dummy-secret');
 assert.equal(await page.evaluate(()=>Object.values(localStorage).some(value=>value.includes('dummy-secret'))),false);
 await fiscal.uncheck();await page.waitForFunction(()=>!document.querySelectorAll('.connections-grid [role=switch]')[1]?.checked);
 assert.equal(saved.fiscal,undefined);assert.ok(saved.contabil);
 await page.getByRole('button',{name:'Esquecer senha',exact:true}).first().click();
 await page.waitForFunction(()=>!document.querySelector('.connections-grid input[type=password]')?.value);
 assert.equal(saved.contabil,undefined);
 await fiscal.check();await page.waitForFunction(()=>document.querySelectorAll('.connections-grid [role=switch]')[1]?.checked);
 offline=true;
 await page.reload();await openSettings();
 await page.getByText('Falha de conexão de demonstração.',{exact:true}).waitFor();
 assert.equal(await fiscal.isChecked(),true);assert.equal(await page.locator('.connections-grid input[type=password]').nth(1).inputValue(),'fiscal-dummy-secret');
 offline=false;defer=true;
 await page.reload();await openSettings();
 await page.getByText('Conectando automaticamente…',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Esquecer senha',exact:true}).nth(1).click();
 await page.waitForFunction(()=>!document.querySelectorAll('.connections-grid [role=switch]')[1]?.checked);
 release();await page.waitForTimeout(100);
 assert.equal(await fiscal.isChecked(),false);assert.equal(await page.locator('.connections-grid input[type=password]').nth(1).inputValue(),'');
 assert.deepEqual(errors,[]);
 console.log('PASS per-bank automatic login, reload, opt-out, forgetting, offline recovery and stale restore protection.');
}finally{release?.();await browser.close();await server.close();}
