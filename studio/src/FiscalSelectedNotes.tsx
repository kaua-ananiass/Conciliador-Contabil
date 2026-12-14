import {useRef,useState,type Dispatch,type SetStateAction} from 'react';
import {GripVertical,X} from 'lucide-react';
import {currency} from './domain';

export default function FiscalSelectedNotes({notes,setNotes,noteKey}:{notes:any[];setNotes:Dispatch<SetStateAction<any[]>>;noteKey:(note:any)=>string}){
 const dragged=useRef('');
 const [active,setActive]=useState(''),[over,setOver]=useState(''),[announcement,setAnnouncement]=useState('');
 function move(from:string,to:string){
  if(!from||from===to)return;
  const source=notes.findIndex(note=>noteKey(note)===from),target=notes.findIndex(note=>noteKey(note)===to);
  if(source<0||target<0)return;
  const next=[...notes],item=next.splice(source,1)[0];next.splice(target,0,item);setNotes(next);
  setAnnouncement(`Nota ${item.number} movida para a posição ${target+1}.`);
 }
 function end(){dragged.current='';setActive('');setOver('');}
 return <div className="fiscal-selected-notes">
  <span className="fiscal-sort-hint">Arraste para ordenar</span>
  {notes.map((note,index)=>{const key=noteKey(note);return <div key={key} className={`fiscal-selected-note${active===key?' is-dragging':''}${over===key&&active!==key?' is-drop-target':''}`} draggable tabIndex={0} role="group" aria-label={`Nota ${note.number}, posição ${index+1} de ${notes.length}`} title="Arraste para mudar a posição. Alt + seta também reordena."
    onDragStart={event=>{dragged.current=key;setActive(key);event.dataTransfer.effectAllowed='move';event.dataTransfer.setData('text/plain',key);}}
    onDragOver={event=>{if(!dragged.current)return;event.preventDefault();event.dataTransfer.dropEffect='move';setOver(key);}}
    onDrop={event=>{event.preventDefault();move(dragged.current,key);end();}}
    onDragEnd={end}
    onKeyDown={event=>{if(!event.altKey||!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key))return;event.preventDefault();event.stopPropagation();const target=index+(['ArrowLeft','ArrowUp'].includes(event.key)?-1:1);if(notes[target])move(key,noteKey(notes[target]));}}>
    <GripVertical size={13} aria-hidden="true"/><span>NF {note.number}</span><small>{currency(Number(note.amount_cents))}</small>
    <button type="button" draggable={false} aria-label={`Remover nota ${note.number}`} onDragStart={event=>event.preventDefault()} onClick={()=>setNotes(current=>current.filter(item=>noteKey(item)!==key))}><X size={12}/></button>
   </div>;})}
  <button type="button" className="fiscal-clear-selection" onClick={()=>setNotes([])}>Limpar seleção</button>
  <span className="fiscal-sort-announcement" role="status" aria-live="polite">{announcement}</span>
 </div>;
}
