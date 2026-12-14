import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const server=await createServer({root:fileURLToPath(new URL('.',import.meta.url)),server:{host:'127.0.0.1',port:0,strictPort:false}});await server.listen();
const browser=await chromium.launch({channel:'chrome',headless:true});let applied=0;
try{
 const page=await browser.newPage({viewport:{width:1440,height:1050}}),errors=[];page.on('pageerror',error=>errors.push(error.message));await page.emulateMedia({reducedMotion:'reduce'});
 const proposal={id:'proposal-test',kind:'rule_update',status:'pending',data:{id:2,before:{contains:'Empresa Beta',supplier_name:'',debit:'',credit:'131',active:true},after:{contains:'Empresa Beta',supplier_name:'',debit:'',credit:'786',active:true}}};
 await page.exposeFunction('__updateApi',async({action})=>{
  if(action==='bootstrap')return {companies:[{id:1,name:'Posto de teste',external_code:'292'}],profiles:{}};
  if(action==='lumen_status')return {configured:false,clients:[],wallet_company_ids:[],last_sync:null};
  if(action==='plans')return [{id:1,name:'Plano'}];
  if(action==='context')return {workbooks:[{id:1,name:'Baixa de Notas - 11/2026',period:'2026-11',mode:'manual'}],accounts:['81','274','297','786'].map(code=>({code,description:'Conta '+code,active:true,verified:true,kind:'analitica'})),banks:[],history_status:{}};
  if(action==='list')return {rows:[],raw_count:0};
  if(action==='guia_rules')return [];
  if(action==='guia_apply'){applied++;return {kind:'rule_update',company:1,plan:1,id:2};}
  return {};
 });
 await page.exposeFunction('__updateChat',async request=>{
  if(request.action==='status')return {connected:true,email:'example@example.com'};
  if(request.action==='models')return {models:[{slug:'example-model',title:'Modelo de teste',visibility:'list'}]};
  if(request.action==='chat')return {message:'Preparei a alteração da regra Empresa Beta: crédito 131 para 786. Confira a prévia antes de aplicar.',proposals:[proposal],errors:[]};
  return {};
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=request=>window.__updateApi(request);window.__ADEN_GUIA_TEST=request=>window.__updateChat(request);});
 await page.goto(server.resolvedUrls.local[0]);const input=page.getByRole('textbox',{name:'Mensagem para a Contia'});await input.fill('Altere o crédito da regra Empresa Beta de 131 para 786.');await input.press('Enter');
 await page.getByRole('region',{name:'Prévia de alteração da configuração'}).waitFor();
 assert.equal(applied,0,'Showing the preview must not apply edits');
 await page.getByText('131',{exact:true}).waitFor();await page.getByText('→ 786',{exact:true}).waitFor();
 await page.screenshot({path:fileURLToPath(new URL('../audit/contia-configuration-preview.png',import.meta.url))});
 await page.getByRole('button',{name:'Aplicar alterações',exact:true}).click();await page.getByText('Salvo no Conciliador',{exact:true}).waitFor();assert.equal(applied,1);assert.equal(await page.getByRole('button',{name:'Aplicar alterações',exact:true}).count(),0);
 assert.equal(await page.getByRole('button',{name:'Ver lançamento',exact:false}).count(),0);
 await page.reload();await page.getByText('Salvo no Conciliador',{exact:true}).waitFor();await page.getByText('→ 786',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Regras',exact:true}).click();
 const ruleInput=page.getByRole('textbox',{name:'Mensagem para a Contia'});await ruleInput.fill('Altere o credito da regra Empresa Beta para 786.');await ruleInput.press('Enter');
 await page.getByRole('region',{name:'Prévia de alteração da configuração'}).waitFor();assert.equal(applied,1,'Editing in the rules screen must wait for review');
 await page.getByRole('button',{name:'Aplicar alterações',exact:true}).click();await page.getByText('Salvo no Conciliador',{exact:true}).waitFor();assert.equal(applied,2);
 assert.deepEqual(errors,[]);console.log('PASS Contia configuration preview edits an existing rule only after confirmation and persists across reload.');
}finally{await browser.close();await server.close();}
