import {describe,it,expect} from 'vitest';
import {decodeChats} from './imposto-chats';
describe('conversations',()=>{
 it('migrates legacy messages and pending proposals without losing their IDs',()=>{
  const store=decodeChats(null,JSON.stringify([{id:'message',role:'assistant',content:'Revise',proposals:[{id:'proposal',kind:'rule',status:'pending',data:{debit:'81'}}]}]));
  expect(store.threads[0].title).toBe('Conversa anterior');expect(store.threads[0].messages[0].proposals?.[0].id).toBe('proposal');
 });
 it('restores the active conversation and keeps file bytes out of message metadata',()=>{
  const store=decodeChats(JSON.stringify({version:1,activeId:'b',threads:[{id:'a',title:'Primeira',messages:[]},{id:'b',title:'Segunda',messages:[{id:'m',role:'user',content:'Veja',attachments:[{id:'f',name:'a.pdf',size:22,mime:'application/pdf',dataUrl:'private-bytes'}]}]}]}),null);
  expect(store.activeId).toBe('b');expect(store.threads).toHaveLength(2);expect(JSON.stringify(store)).not.toContain('private-bytes');
 });
 it('rejects corrupt/newer history so it can be preserved instead of overwritten',()=>{
  expect(()=>decodeChats('{bad',null)).toThrow();expect(()=>decodeChats('{"version":2,"threads":[]}',null)).toThrow();
 });
 it('preserves image conversations and treats older conversations as normal chat',()=>{
  const store=decodeChats(JSON.stringify({version:1,activeId:'image',threads:[{id:'old',title:'Anterior',messages:[]},{id:'image',title:'Foto',mode:'image',messages:[]}]}),null);
  expect(store.threads[0].mode).toBe('chat');expect(store.threads[1].mode).toBe('image');expect(store.activeId).toBe('image');
 });
});
