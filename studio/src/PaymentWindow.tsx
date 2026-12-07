import {useEffect,useRef,type ReactNode} from 'react';
import {X} from 'lucide-react';

export default function PaymentWindow({title,onClose,children}:{title:string;onClose:()=>void;children:ReactNode}){
 const ref=useRef<HTMLDialogElement>(null);
 useEffect(()=>{
  const dialog=ref.current;
  dialog?.showModal();
  dialog?.querySelector<HTMLInputElement>('input:not([readonly]):not([disabled])')?.focus({preventScroll:true});
  return()=>dialog?.close();
 },[]);
 return <dialog ref={ref} className="payment-window payment-experience" aria-label={title}
   onCancel={event=>{event.preventDefault();onClose();}}
   onClick={event=>{if(event.target===ref.current)onClose();}}>
   <button type="button" className="icon payment-window-close" aria-label="Fechar lançamento" onClick={onClose}><X size={19}/></button>
   {children}
 </dialog>;
}
