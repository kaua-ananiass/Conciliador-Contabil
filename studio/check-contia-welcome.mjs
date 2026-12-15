import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const server=await createServer({root:fileURLToPath(new URL('.',import.meta.url)),server:{host:'127.0.0.1',port:0,strictPort:false}});await server.listen();
const browser=await chromium.launch({channel:'chrome',headless:true});let applied=0,queries=0,releaseBootstrap,firstBootstrap=true;
try{
 const viewport={width:Number(process.env.CONTIA_QA_WIDTH||1440),height:Number(process.env.CONTIA_QA_HEIGHT||1050)};
 const page=await browser.newPage({viewport}),errors=[];page.on('pageerror',error=>errors.push(error.message));await page.emulateMedia({reducedMotion:'reduce'});
 const form={payment_date:'2026-11-20',supplier_name:'Fornecedor teste',document:'123 / 456',bank_name:'Banco Exemplo - Conta 0001 - Empresa Demonstracao',amount:'101,50',description:'Pagamento múltiplo'};
 const parts=[{side:'debit',code:'81',amount:'100,00',document:'123'},{side:'debit',code:'274',amount:'1,50',document:'456'},{side:'credit',code:'297',amount:'101,50',document:'123 / 456'}];
 const proposal={id:'proposal-test',kind:'payment_update',status:'pending',data:{count:1,skipped:[],items:[{id:12,before:{form,parts},after:{form,parts:parts.map(part=>part.side==='credit'?{...part,code:'786'}:part)}}]}};
 await page.exposeFunction('__updateApi',async({action})=>{
  if(action==='bootstrap'){if(firstBootstrap){firstBootstrap=false;await new Promise(resolve=>{releaseBootstrap=resolve;});}else await new Promise(resolve=>setTimeout(resolve,2600));return {companies:[{id:1,name:'Posto de teste',external_code:'101'}],profiles:{}};}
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
 assert.equal(await welcome.evaluate(el=>el.tagName),'DIV','Opening must not close a native modal over the app');
 assert.equal(await page.locator('.app').evaluate(el=>el.inert),true);
 await welcome.getByRole('heading',{name:'Conciliador Contábil',exact:true}).waitFor();
 assert.equal(await welcome.locator('button').count(),0);assert.equal(await welcome.locator('.contia-writing').count(),1);
 await page.getByRole('progressbar',{name:'Carregando o Conciliador'}).waitFor();
 assert.ok((await page.locator('.contia-welcome-character').boundingBox()).width>=Math.min(330,Math.max(220,Math.min(viewport.width,viewport.height)*.32))-1,'Loading mascot should adapt to window size');
 await page.waitForTimeout(1900);assert.equal(await welcome.count(),1,'Intro must stay open while app data loads');
 assert.equal(await page.getByRole('progressbar').getAttribute('aria-valuenow'),null);
 await page.screenshot({path:fileURLToPath(new URL('../audit/contia-welcome-2d.png',import.meta.url))});
 const restingWidth=(await welcome.locator('.contia-mascot').boundingBox()).width;
 releaseBootstrap();
 await page.waitForFunction(()=>document.querySelector('.contia-welcome.is-greeting'));
 await welcome.locator('.contia-mascot').evaluate(el=>{for(const animation of el.getAnimations({subtree:true})){animation.pause();animation.currentTime=650;}});
 const greetingWidth=(await welcome.locator('.contia-mascot').boundingBox()).width;
 assert.ok(greetingWidth>restingWidth*1.65,'Contia should become much larger for the wink');
 const titleBox=await welcome.locator('h1').boundingBox();
 assert.ok(await page.evaluate(({x,y})=>!!document.elementFromPoint(x,y)?.closest('.contia-welcome-character'),{x:titleBox.x+titleBox.width/2,y:titleBox.y+titleBox.height/2}),'The enlarged portrait should appear in front of the program name');
 assert.equal(await welcome.locator('.contia-water-hole').getAttribute('r'),'0','Water transition should wait until the wink finishes');
 const wink=await welcome.locator('.contia-eye').evaluateAll(eyes=>eyes.map(eye=>new DOMMatrix(getComputedStyle(eye).transform).d));
 assert.ok(wink[0]>.9&&wink[1]<.2,'Only one eye should close for the wink');
 assert.equal(await welcome.locator('.contia-mascot').getAttribute('data-activity'),'organizing');
 assert.equal(await welcome.locator('.contia-sheet-front').evaluate(el=>getComputedStyle(el).animationName),'contia-boot-ledger');
 await page.screenshot({path:fileURLToPath(new URL('../audit/contia-welcome-wink.png',import.meta.url))});
 await welcome.locator('.contia-mascot').evaluate(el=>{for(const animation of el.getAnimations({subtree:true}))animation.play();});
 await page.waitForFunction(()=>document.documentElement.dataset.contiaFlight==='true');
 await page.locator('.app .contia-welcome-identity>.contia-mascot').evaluate(el=>{el.style.transform='translateY(-18px)';});
 const source=page.locator('.contia-welcome-character');await page.waitForTimeout(350);
 const water=welcome.locator('.contia-water-transition'),waterBox=await water.boundingBox();
 assert.equal(waterBox.width,viewport.width);assert.equal(waterBox.height,viewport.height);
 assert.equal(await water.evaluate(el=>getComputedStyle(el).pointerEvents),'none');
 const radius=Number(await water.locator('.contia-water-hole').getAttribute('r'));
 assert.ok(radius>0&&radius<800,'Water should be partway across the screen during the flight');
 await page.waitForTimeout(80);
 assert.ok(Number(await water.locator('.contia-water-hole').getAttribute('r'))>radius,'Wave must actually advance, not only expose an animation name');
 assert.equal(await water.locator('.contia-water-ripples').evaluate(el=>getComputedStyle(el).opacity),'1');
 assert.equal(await source.locator('canvas').count(),0,'Opening should use the original 2D portrait');
 const turn=await source.locator('.contia-mascot').evaluate(el=>el.getAnimations().find(animation=>animation.effect?.getKeyframes().length===6)?.effect?.getKeyframes().map(frame=>String(frame.transform)));
 assert.ok(turn?.length>=6,'Flight should have a rounded squash-and-stretch turn');
 assert.ok(turn.every(transform=>!transform.includes('rotateY')&&!transform.includes('perspective')),'Portrait must never turn edge-on');
 for(const transform of turn){const scale=transform.match(/scale\(([^,]+)/);const width=scale?Number(scale[1]):Number(transform.match(/matrix\(([^,]+)/)?.[1]);assert.ok(width>=.84,'Portrait should retain at least 84% of its width');}
 assert.ok(await source.evaluate(el=>el.getAnimations().some(animation=>animation.effect?.getKeyframes().some(frame=>String(frame.transform).includes('translate(')&&String(frame.transform).includes('scale(')))),'Contia should travel and resize toward its home position');
 await page.screenshot({path:fileURLToPath(new URL('../audit/contia-welcome-transition.png',import.meta.url))});
 await page.setViewportSize(viewport.width>1100?{width:1024,height:720}:{width:1440,height:1050});
 await source.evaluate(el=>{
  const flight=el.getAnimations().find(animation=>animation.effect?.getKeyframes().some(frame=>String(frame.transform).includes('translate(')&&String(frame.transform).includes('scale(')));
  const turn=el.querySelector('.contia-mascot').getAnimations().find(animation=>animation.effect?.getKeyframes().length===6);
  for(const animation of [flight,turn]){animation.pause();animation.currentTime=1449;}
 });
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 const landed=await source.locator('.contia-mascot').boundingBox(),destination=await page.locator('.app .contia-welcome-identity>.contia-mascot').boundingBox();
 assert.ok(Math.abs(landed.y-destination.y)<2&&Math.abs(landed.x-destination.x)<2,`Landing must track the exact destination even when it moves during flight: ${JSON.stringify({landed,destination})}`);
 assert.ok(Math.abs(landed.width-destination.width)<2&&Math.abs(landed.height-destination.height)<2);
 await source.evaluate(el=>{for(const animation of el.getAnimations())animation.play();});
 const frames=await page.evaluate(()=>new Promise(resolve=>{
  const frames=[],start=performance.now();
  const sample=()=>{
   const main=document.querySelector('.app>main'),header=document.querySelector('.app>.topbar');
   const mainStyle=getComputedStyle(main),headerStyle=getComputedStyle(header);
   frames.push({main:mainStyle.opacity,header:headerStyle.opacity,transform:mainStyle.transform,scroll:scrollY,opening:!!document.querySelector('.contia-welcome')});
   if(performance.now()-start<900)requestAnimationFrame(sample);else resolve(frames);
  };requestAnimationFrame(sample);
 }));
 assert.ok(frames.every(frame=>frame.main==='1'&&frame.header==='1'&&frame.transform==='none'&&frame.scroll===0),'Interface should stay opaque and stationary through the handoff');
 assert.equal(frames.at(-1).opening,false);
 await welcome.waitFor({state:'detached',timeout:7000});
 assert.equal(await page.locator('.app').evaluate(el=>el.inert),false);
 assert.equal(await page.locator('.contia-welcome-identity>.contia-mascot').isVisible(),true);
 assert.equal(await page.locator('.app').getAttribute('data-welcome'),'revealed');
 assert.equal(await page.locator('.app>main').evaluate(el=>getComputedStyle(el).opacity),'1','The interface must not fade out again after the water overlay closes');
 await page.getByRole('button',{name:'Lançamentos',exact:true}).click();assert.equal(await welcome.count(),0);
 await page.reload();await welcome.waitFor();await page.waitForTimeout(2800);await page.keyboard.press('Escape');await welcome.waitFor({state:'detached'});
 await page.emulateMedia({reducedMotion:'reduce'});await page.reload();await welcome.waitFor();
 assert.equal(await welcome.locator('canvas').count(),0);
 await welcome.waitFor({state:'detached',timeout:7000});
 assert.deepEqual(errors,[]);console.log('PASS Contia animated welcome, skip, automatic dismissal and no replay on tab navigation.');
}finally{await browser.close();await server.close();}
