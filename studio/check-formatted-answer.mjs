import {chromium} from '@playwright/test';import assert from 'node:assert/strict';import {mkdir} from 'node:fs/promises';
const browser=await chromium.launch({headless:true,channel:'chrome'}),page=await browser.newPage({viewport:{width:1440,height:1200}}),errors=[];page.on('pageerror',error=>errors.push(error.message));
try{
 await page.route('http://127.0.0.1:1435/answer-probe',route=>route.fulfill({contentType:'text/html',body:'<!doctype html><html data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><div id="root"></div><script type="module" src="/qa/formatted-answer-probe.tsx"></script></body></html>'}));
 await page.goto('http://127.0.0.1:1435/answer-probe');const answer=page.locator('.guia-message.assistant .contia-rich-text');await answer.waitFor();
 await page.waitForTimeout(350);assert.equal((await answer.innerText()).includes('**'),false);
 await page.waitForFunction(()=>document.querySelector('.guia-message.assistant .contia-rich-text')?.getAttribute('aria-busy')==='false');
 assert.equal(await answer.locator('h2').count(),2);assert.equal(await answer.locator('h3').count(),1);assert.equal(await answer.locator('table tbody tr').count(),4);assert.equal(await answer.locator('ol>li').count(),3);assert.equal(await answer.locator('ul>li').count(),2);assert.equal(await answer.locator('blockquote').count(),1);
 assert.ok(await page.locator('.plain-answer strong').count()>=3);assert.equal(await page.evaluate(()=>window.__unsafe),false);assert.equal(await page.locator('.safe-answer a[href^="javascript"]').count(),0);assert.equal(await page.locator('.safe-answer script').count(),0);
 const link=page.locator('.safe-answer a');assert.equal(await link.getAttribute('rel'),'noopener noreferrer');
 await mkdir('../audit/contia-respostas',{recursive:true});await page.screenshot({path:'../audit/contia-respostas/formatada-desktop.png',fullPage:true});
 await page.setViewportSize({width:390,height:844});await page.waitForTimeout(200);assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);await page.screenshot({path:'../audit/contia-respostas/formatada-mobile.png',fullPage:true});
 await page.emulateMedia({reducedMotion:'reduce'});await page.reload();await answer.waitFor();assert.equal(await answer.getAttribute('aria-busy'),'false');
 assert.deepEqual(errors,[]);console.log('PASS rich headings, tables, steps, fact highlights, progressive reveal, safe rendering, mobile and reduced motion');
}finally{await browser.close();}
