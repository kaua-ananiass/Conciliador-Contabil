import {useEffect,useRef,type ReactNode} from 'react';
import {createPortal} from 'react-dom';
import {X,Settings2} from 'lucide-react';
import './chatgpt-account-drawer.css';

export function ChatGPTAccountDrawer({open,onClose,children}:{open:boolean;onClose:()=>void;children:ReactNode}){
 const dialog=useRef<HTMLDialogElement>(null);
 useEffect(()=>{
  const element=dialog.current;if(!element)return;
  let timer:number|undefined;
  if(open){element.removeAttribute('data-closing');if(!element.open)element.showModal();}
  else if(element.open){element.setAttribute('data-closing','true');timer=window.setTimeout(()=>element.close(),220);}
  return()=>window.clearTimeout(timer);
 },[open]);
 return createPortal(<dialog ref={dialog} className="chatgpt-account-drawer" aria-labelledby="chatgpt-drawer-title" onCancel={event=>{event.preventDefault();onClose();}} onClick={event=>{
  if(event.target!==event.currentTarget)return;
  const box=event.currentTarget.getBoundingClientRect();
  if(event.clientX<box.left||event.clientX>box.right||event.clientY<box.top||event.clientY>box.bottom)onClose();
 }}>
  <header className="chatgpt-drawer-header"><div><span><Settings2 size={14}/>CONTIA</span><h2 id="chatgpt-drawer-title">Conta ChatGPT</h2></div><button type="button" autoFocus className="icon" aria-label="Fechar configurações do ChatGPT" onClick={onClose}><X size={18}/></button></header>
  {children}
 </dialog>,document.body);
}
