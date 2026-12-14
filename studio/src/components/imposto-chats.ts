import {useEffect,useState,type SetStateAction} from 'react';
import type {ReceiptMeta} from './receipt-files';
export type Proposal={id:string;kind:'payment'|'rule'|'payment_update'|'rule_update'|'rule_delete'|'bank'|'bank_update'|'workbook_update';data:any;status:string;result?:any};
export type Message={id:string;role:'user'|'assistant';content:string;proposals?:Proposal[];errors?:string[];completed?:boolean;attachments?:ReceiptMeta[];rule_choices?:Array<{id:number;contains:string;supplier_name:string;debit:string;credit:string}>;rule_decision?:{ids:number[];use:boolean}};
export type ChatMode='chat'|'image';
export type Chat={id:string;title:string;mode:ChatMode;messages:Message[];createdAt:number;updatedAt:number};
export type ChatStore={version:1;activeId:string;threads:Chat[]};
export function freshChat(mode:ChatMode='chat'):Chat{const now=Date.now();return{id:crypto.randomUUID(),mode,title:mode==='image'?'Nova análise':'Nova conversa',messages:[],createdAt:now,updatedAt:now};}
function messages(value:any):Message[]{return Array.isArray(value)?value.filter(m=>m&&['user','assistant'].includes(m.role)&&typeof m.content==='string').map(m=>({...m,id:typeof m.id==='string'?m.id:crypto.randomUUID(),proposals:Array.isArray(m.proposals)?m.proposals.filter((p:any)=>p&&typeof p.id==='string'&&['pending','applied','dismissed'].includes(p.status)&&((p.kind==='payment'&&p.data?.form&&Array.isArray(p.data.parts))||(p.kind==='rule'&&p.data)||(p.kind==='payment_update'&&Array.isArray(p.data?.items))||(['rule_update','rule_delete','bank','bank_update','workbook_update'].includes(p.kind)&&p.data&&('before' in p.data)&&('after' in p.data)))):[],attachments:Array.isArray(m.attachments)?m.attachments.filter((f:any)=>f&&typeof f.id==='string'&&typeof f.name==='string'&&typeof f.mime==='string'&&typeof f.size==='number').map((f:any)=>({id:f.id,name:f.name,mime:f.mime,size:f.size})):[],errors:Array.isArray(m.errors)?m.errors.filter((e:any)=>typeof e==='string'):[]})):[];}
export function decodeChats(raw:string|null,legacy:string|null):ChatStore{
 if(raw){const parsed=JSON.parse(raw);if(parsed.version!==1||!Array.isArray(parsed.threads)||!parsed.threads.length)throw Error('Histórico de conversas inválido.');const threads:Chat[]=parsed.threads.map((t:any)=>{if(!t||typeof t.id!=='string'||typeof t.title!=='string'||!Array.isArray(t.messages))throw Error('Conversa inválida.');return{id:t.id,title:t.title.slice(0,100),mode:t.mode==='image'?'image':'chat',messages:messages(t.messages),createdAt:Number(t.createdAt)||Date.now(),updatedAt:Number(t.updatedAt)||Date.now()};});return{version:1,activeId:threads.some(t=>t.id===parsed.activeId)?parsed.activeId:threads[0].id,threads};}
 const chat=freshChat();if(legacy){chat.messages=messages(JSON.parse(legacy));if(chat.messages.length)chat.title='Conversa anterior';}return{version:1,activeId:chat.id,threads:[chat]};
}
export function useImpostoChats(scope:string,legacyKey:string){
 const key=`aden.imposto.chats.${scope}`;
 const [loaded]=useState(()=>{try{return {store:decodeChats(localStorage.getItem(key),localStorage.getItem(legacyKey)),invalid:false};}catch{const chat=freshChat();return{store:{version:1,activeId:chat.id,threads:[chat]} as ChatStore,invalid:true};}});
 const [store,setStore]=useState(loaded.store),[storageError,setStorageError]=useState(loaded.invalid?'O histórico local não pôde ser lido e foi preservado. As novas mensagens desta sessão não serão salvas.':'');
 useEffect(()=>{if(loaded.invalid)return;try{localStorage.setItem(key,JSON.stringify(store));setStorageError('');}catch{setStorageError('Não foi possível salvar a conversa neste computador. As mensagens continuam disponíveis nesta sessão.');}},[store,key,loaded.invalid]);
 const chat=store.threads.find(t=>t.id===store.activeId)||store.threads[0];
 function setMessages(update:SetStateAction<Message[]>){setStore(current=>({...current,threads:current.threads.map(t=>{if(t.id!==current.activeId)return t;const rows=typeof update==='function'?update(t.messages):update;const first=rows.find(m=>m.role==='user');return{...t,messages:rows,title:(t.title==='Nova conversa'||t.title==='Nova análise')?(first?.attachments?.[0]?.name||first?.content.slice(0,55)||t.title):t.title,updatedAt:Date.now()};})}));}
 function create(mode:ChatMode='chat'){const next=freshChat(mode);setStore(current=>({...current,activeId:next.id,threads:[next,...current.threads]}));}
 function select(id:string){setStore(current=>current.threads.some(t=>t.id===id)?{...current,activeId:id}:current);}
 function rename(id:string,title:string){if(title.trim())setStore(current=>({...current,threads:current.threads.map(t=>t.id===id?{...t,title:title.trim().slice(0,100)}:t)}));}
 function remove(id:string){setStore(current=>{const rows=current.threads.filter(t=>t.id!==id),mode=current.threads.find(t=>t.id===id)?.mode||'chat';let target=rows.find(t=>t.mode===mode);if(!target&&current.activeId===id){target=freshChat(mode);rows.unshift(target);}return{...current,threads:rows,activeId:current.activeId===id?target!.id:current.activeId};});}
 return{chat,chats:store.threads,messages:chat.messages,setMessages,create,select,rename,remove,storageError};
}
