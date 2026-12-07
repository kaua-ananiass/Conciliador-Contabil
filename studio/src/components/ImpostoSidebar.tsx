import {useState} from 'react';
import {Plus,Search,Pencil,Trash2,PanelLeftClose,MessageSquare} from 'lucide-react';
import type {Chat} from './imposto-chats';
export function ImpostoSidebar({chats,active,busy,onNew,onSelect,onRename,onDelete,onCollapse,imagesOnly=false}:{chats:Chat[];active:string;busy:boolean;onNew:()=>void;onSelect:(id:string)=>void;onRename:(id:string,title:string)=>void;onDelete:(id:string)=>void;onCollapse:()=>void;imagesOnly?:boolean}){
 const [search,setSearch]=useState(''),[editing,setEditing]=useState(''),[title,setTitle]=useState('');
 return <aside className="imposto-sidebar" aria-label="Conversas da Contia"><header><strong>Suas conversas</strong><button className="icon" aria-label="Recolher conversas" onClick={onCollapse}><PanelLeftClose size={16}/></button></header>
  <button className="imposto-new-chat" disabled={busy} onClick={onNew}><Plus size={16}/>{imagesOnly?'Nova análise':'Nova conversa'}</button>
  <label className="imposto-chat-search"><Search size={14}/><input aria-label="Buscar conversa" value={search} placeholder="Buscar conversa" onChange={e=>setSearch(e.target.value)}/></label>
  <div className="imposto-chat-list">{chats.filter(chat=>(chat.title+' '+chat.messages.map(m=>m.content+' '+(m.attachments||[]).map(f=>f.name).join(' ')).join(' ')).toLocaleLowerCase().includes(search.toLocaleLowerCase())).map(chat=><div className={`imposto-chat-row ${chat.id===active?'active':''}`} key={chat.id}>
   {editing===chat.id?<input className="imposto-rename-chat" aria-label="Nome da conversa" autoFocus value={title} maxLength={100} onChange={e=>setTitle(e.target.value)} onBlur={()=>{onRename(chat.id,title);setEditing('');}} onKeyDown={e=>{if(e.key==='Enter'){onRename(chat.id,title);setEditing('');}if(e.key==='Escape')setEditing('');}}/>:<button className="imposto-chat-select" disabled={busy} aria-pressed={chat.id===active} onClick={()=>onSelect(chat.id)}><MessageSquare size={13}/><span>{chat.title}</span></button>}
   <div className="imposto-chat-row-actions"><small>{chat.messages.length?`${chat.messages.length} mensagens`:'Comece por aqui'}</small><button className="icon" aria-label={`Renomear conversa ${chat.title}`} disabled={busy} onClick={()=>{setTitle(chat.title);setEditing(chat.id);}}><Pencil size={12}/></button><button className="icon" aria-label={`Excluir conversa ${chat.title}`} disabled={busy} onClick={()=>onDelete(chat.id)}><Trash2 size={12}/></button></div>
  </div>)}</div><footer>Conversas desta empresa e plano<br/>Salvas neste computador</footer>
 </aside>;
}
