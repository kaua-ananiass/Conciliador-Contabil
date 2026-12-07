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
let browser,page,connected=false,releaseFirst;const errors=[],attachmentCalls=[],imageCalls=[];let prepared=0;
try{
 await run(['qa/seed_studio.py',data]);
 browser=await chromium.launch({headless:true,channel:'chrome'});page=await browser.newPage({viewport:{width:1440,height:1050}});page.setDefaultTimeout(45000);page.on('pageerror',e=>errors.push(e.message));
 await page.exposeFunction('__guiaInvoke',request=>api(request.action,request.payload));
 await page.exposeFunction('__guiaChat',async request=>{
  if(request.action==='status')return {connected,email:connected?'teste@example.com':null};
  if(request.action==='login'){connected=true;return {connected,email:'teste@example.com',client_id:'test-registration',accounts:[{id:'test-registration',label:'Conta de teste'}]};}
  if(request.action==='models')return {models:[{slug:'test-model',title:'Modelo de teste',visibility:'list'}]};
  if(request.action==='chat'){
   if(request.focus==='image'){
    imageCalls.push(request);assert.ok(request.attachments.length&&request.attachments.every(file=>file.dataUrl.startsWith('data:image/png;base64,')));
    return api('guia_prepare',{company:request.company,plan:request.plan,rule_decision:request.rule_decision,response:JSON.stringify({message:'Imagem de teste: total R$ 1.012,46. Esta resposta trata somente da imagem desta conversa.',actions:[]})});
   }
   if(request.attachments?.length){
    attachmentCalls.push(request.attachments);assert.ok(request.attachments.every(file=>file.dataUrl.startsWith('data:application/pdf;base64,')||file.dataUrl.startsWith('data:image/png;base64,')));
    return api('guia_prepare',{company:request.company,plan:request.plan,rule_decision:request.rule_decision,response:JSON.stringify({message:'Total pago: R$ 1.012,46. Principal: R$ 1.000,00. Juros separados: R$ 12,46. Revise antes de aplicar.',actions:request.prompt==='Confirme os juros'?[]:[{kind:'payment',data:{payment_date:'2026-12-01',supplier_name:'FORNECEDOR TESTE',document:'123',bank_name:'BANCO TESTE',amount:'1.012,46',parts:[{side:'debit',code:'81',amount:'1.000,00'},{side:'debit',code:'274',amount:'12,46',name:'Juros'},{side:'credit',code:'131',amount:'1.012,46'}]}}]})});
   }
   if(request.prompt==='__test_scroll__')return api('guia_prepare',{company:request.company,plan:request.plan,rule_decision:request.rule_decision,response:JSON.stringify({message:Array.from({length:80},(_,i)=>`Linha ${i+1}: resposta longa para verificar o acompanhamento da conversa.`).join('\n'),actions:[]})});
   if(request.prompt==='__test_error__')throw Error('Falha de teste do transporte. Tente novamente.');
   if(prepared===0)await new Promise(resolve=>{releaseFirst=resolve;});
   const context=await api('guia_context',{company:request.company,plan:request.plan});assert.equal(context.company.id,1);
   const rule=request.prompt.toLowerCase().includes('regra');
   const action=rule?{kind:'rule',data:{contains:'BANCO TESTE',supplier_name:'',debit:'81',credit:'786'}}:{kind:'payment',data:{payment_date:'2026-12-01',supplier_name:'FORNECEDOR GUIA',bank_name:'BANCO TESTE',amount:'250,00',document:'987',description:'Pagamento pelo assistente',parts:[{side:'debit',code:'81',amount:'250,00'},{side:'credit',code:'786',amount:'250,00'}]}};
   prepared++;return api('guia_prepare',{company:request.company,plan:request.plan,rule_decision:request.rule_decision,response:JSON.stringify({message:'Preparei uma proposta para você revisar. Ela ainda não foi aplicada.',actions:[action]})});
  }
  throw Error('Unexpected ChatGPT action '+request.action);
 });
 await page.addInitScript(()=>{window.__ADEN_TEST_INVOKE=request=>window.__guiaInvoke(request);window.__ADEN_GUIA_TEST=request=>window.__guiaChat(request);});



 await page.addInitScript(()=>localStorage.setItem('aden.appearance','dark'));
 await page.goto('http://127.0.0.1:1435');
 await page.getByRole('region',{name:'Contia, sua assistente contábil inteligente'}).waitFor();
 await page.getByRole('button',{name:'Lan\u00e7amentos',exact:true}).click();
 const from=page.getByLabel('Data inicial dos lan\u00e7amentos',{exact:true}),to=page.getByLabel('Data final dos lan\u00e7amentos',{exact:true});
 assert.equal(await from.getAttribute('type'),'text');
 await from.click();await from.pressSequentially('01112026');assert.equal(await from.inputValue(),'01/11/2026');
 await from.press('Enter');assert.equal(await to.evaluate(el=>document.activeElement===el),true);
 await to.pressSequentially('30112026');assert.equal(await to.inputValue(),'30/11/2026');
 assert.equal(await from.evaluate(el=>getComputedStyle(el).cursor),'text');
 assert.equal(await from.locator('..').evaluate(el=>getComputedStyle(el).borderTopWidth),'1px');
 await from.evaluate(el=>{el.focus();el.setSelectionRange(3,5);});await from.pressSequentially('12');assert.equal(await from.inputValue(),'01/12/2026');
 await from.fill('31022026');assert.equal(await from.getAttribute('aria-invalid'),'true');
 await from.fill('01112026');await from.evaluate(el=>{el.focus();el.setSelectionRange(3,3);});await from.press('Backspace');assert.equal(await from.inputValue(),'01/12/026');
 await from.fill('01112026');await to.fill('30112026');await page.waitForTimeout(700);
 await page.screenshot({path:path.join(out,'neon-campos-data.png'),fullPage:true});
 await page.getByRole('button',{name:'Limpar per\u00edodo',exact:true}).click();assert.equal(await from.inputValue(),'');assert.equal(await to.inputValue(),'');
 assert.deepEqual(errors,[]);console.log('PASS text caret, date masking, Enter navigation, editing, invalid dates and clear');
}finally{await browser?.close();}
