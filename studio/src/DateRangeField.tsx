import {useEffect,useRef,useState,type RefObject} from 'react';
import {CalendarDays} from 'lucide-react';
import {isoToDate,maskDate} from './domain';

type Props={label:string;ariaLabel:string;value:string;onChange:(value:string)=>void;inputRef?:RefObject<HTMLInputElement|null>;onEnter:()=>void};
function validISO(text:string){
 if(!/^\d{2}\/\d{2}\/\d{4}$/.test(text))return '';
 const [day,month,year]=text.split('/').map(Number),date=new Date(0);
 date.setFullYear(year,month-1,day);date.setHours(0,0,0,0);
 return year>=1900&&year<=9999&&date.getFullYear()===year&&date.getMonth()===month-1&&date.getDate()===day?`${year}-${String(month).padStart(2,'0')}-${String(day).padStart(2,'0')}`:'';
}
export default function DateRangeField({label,ariaLabel,value,onChange,inputRef,onEnter}:Props){
 const [draft,setDraft]=useState(()=>isoToDate(value)),ownRef=useRef<HTMLInputElement>(null),emitted=useRef(value);
 const ref=inputRef||ownRef;
 useEffect(()=>{if(value!==emitted.current){setDraft(isoToDate(value));emitted.current=value;}},[value]);
 const invalid=!!draft&&draft.length===10&&!validISO(draft);
 function update(raw:string,position:number){
  const digits=raw.slice(0,position).replace(/\D/g,'').length,next=maskDate(raw);
  setDraft(next);const iso=validISO(next);emitted.current=iso;onChange(iso);
  let caret=0,count=0;while(caret<next.length&&count<digits){if(/\d/.test(next[caret]))count++;caret++;}
  requestAnimationFrame(()=>{if(document.activeElement===ref.current)ref.current?.setSelectionRange(caret,caret);});
 }
 return <label className="date-range-field" data-invalid={invalid}>
  <span>{label}</span><CalendarDays size={14} aria-hidden="true"/>
  <input ref={ref} type="text" inputMode="numeric" autoComplete="off" placeholder="dd/mm/aaaa" aria-label={ariaLabel} aria-invalid={invalid||undefined} value={draft}
   onChange={e=>update(e.target.value,e.target.selectionStart??e.target.value.length)}
   onKeyDown={e=>{
    const input=e.currentTarget,pos=input.selectionStart||0;
    if(e.key==='Backspace'&&pos===input.selectionEnd&&pos>0&&draft[pos-1]==='/'){
     e.preventDefault();update(draft.slice(0,pos-2)+draft.slice(pos),pos-2);return;
    }
    if(e.key==='Enter'){e.preventDefault();if(!draft||validISO(draft))onEnter();else{input.setCustomValidity('Informe uma data válida no formato dd/mm/aaaa.');input.reportValidity();}}
   }} onInput={e=>e.currentTarget.setCustomValidity('')}/>
  {invalid&&<span className="date-range-error" role="alert">Data inválida</span>}
 </label>;
}
