import {useRef,useState,type Dispatch,type SetStateAction,type PointerEvent,type KeyboardEvent} from 'react';
import type {Part} from './domain';

export function usePartReorder(parts:Part[],setParts:Dispatch<SetStateAction<Part[]>>,onChange:()=>void){
 const pointer=useRef<{key:string;id:number;y:number;active:boolean;target:string}|null>(null);
 const [drag,setDrag]=useState<{key:string;target:string;offset:number}|null>(null);
 const [announcement,setAnnouncement]=useState('');
 function move(key:string,target:string){
  const from=parts.findIndex(part=>part.key===key),to=parts.findIndex(part=>part.key===target);
  if(from<0||to<0||from===to)return;
  setParts(current=>{const source=current.findIndex(part=>part.key===key),destination=current.findIndex(part=>part.key===target);if(source<0||destination<0)return current;const next=[...current],item=next.splice(source,1)[0];next.splice(destination,0,item);return next;});
  onChange();setAnnouncement(`Partida movida para a posição ${to+1}.`);
 }
 function finish(event:PointerEvent<HTMLButtonElement>,cancel=false){
  const current=pointer.current;if(!current||current.id!==event.pointerId)return;
  if(event.currentTarget.hasPointerCapture(event.pointerId))event.currentTarget.releasePointerCapture(event.pointerId);
  if(!cancel&&current.active)move(current.key,current.target);
  pointer.current=null;setDrag(null);
 }
 function handle(key:string){return {
  onPointerDown:(event:PointerEvent<HTMLButtonElement>)=>{
   if(event.button!==0)return;event.preventDefault();event.stopPropagation();event.currentTarget.focus({preventScroll:true});event.currentTarget.setPointerCapture(event.pointerId);
   pointer.current={key,id:event.pointerId,y:event.clientY,active:false,target:key};
  },
  onPointerMove:(event:PointerEvent<HTMLButtonElement>)=>{
   const current=pointer.current;if(!current||current.id!==event.pointerId)return;
   const offset=event.clientY-current.y;if(!current.active&&Math.abs(offset)<4)return;current.active=true;
   // The grip sits outside the input grid. Match the row's vertical band so
   // dragging straight up/down works without moving the pointer into a field.
   const container=event.currentTarget.closest('.parts');
   const target=Array.from(container?.querySelectorAll<HTMLElement>('[data-part-key]')||[]).find(row=>{
    if(row.dataset.partKey===key)return false;
    const rect=row.getBoundingClientRect();return event.clientY>=rect.top-6&&event.clientY<=rect.bottom+6;
   });
   current.target=target?.dataset.partKey||key;setDrag({key,target:current.target,offset});
  },
  onPointerUp:(event:PointerEvent<HTMLButtonElement>)=>finish(event),
  onPointerCancel:(event:PointerEvent<HTMLButtonElement>)=>finish(event,true),
  onLostPointerCapture:()=>{pointer.current=null;setDrag(null);},
  onKeyDown:(event:KeyboardEvent<HTMLButtonElement>)=>{
   if(!['ArrowUp','ArrowDown'].includes(event.key))return;event.preventDefault();event.stopPropagation();
   const index=parts.findIndex(part=>part.key===key),target=parts[index+(event.key==='ArrowUp'?-1:1)];if(target)move(key,target.key);
  },
 };}
 function dropPosition(key:string){if(!drag||drag.target!==key||drag.key===key)return undefined;return parts.findIndex(part=>part.key===drag.key)<parts.findIndex(part=>part.key===key)?'after':'before';}
 return {drag,handle,dropPosition,announcement};
}
