import {useEffect,useLayoutEffect,useId,useMemo,useRef,useState} from 'react';
import {Building2,Check,ChevronDown,Search,X} from 'lucide-react';
import type {Company} from './domain';
import './company-switcher.css';

type Props={companies:Company[];selected?:Company;portfolio:string;disabled:boolean;onPortfolio:(value:string)=>void;onSelect:(id:number)=>void};
const normalize=(text:string)=>text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
export default function CompanySwitcher({companies,selected,portfolio,disabled,onPortfolio,onSelect}:Props){
 const [open,setOpen]=useState(false),[query,setQuery]=useState(''),[position,setPosition]=useState({top:0,left:0,width:410,height:400});
 const root=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null),search=useRef<HTMLInputElement>(null),id=useId();
 const results=useMemo(()=>companies.filter(c=>{const term=normalize(query.trim());return !term||normalize(`${c.name} ${c.external_code} ${c.tax_id}`).includes(term)||!!query.replace(/\D/g,'')&&/^[-.\/\d\s]+$/.test(query)&&String(c.tax_id||'').replace(/\D/g,'').includes(query.replace(/\D/g,''));}),[companies,query]);
 useLayoutEffect(()=>{
  if(!open)return;
  const place=()=>{const rect=trigger.current?.getBoundingClientRect();if(!rect)return;const width=Math.min(410,innerWidth-32),top=rect.bottom+10;setPosition({top,left:Math.max(16,Math.min(rect.right-width,innerWidth-width-16)),width,height:Math.max(80,innerHeight-top-222)});};
  place();window.addEventListener('resize',place);window.addEventListener('scroll',place,true);
  return()=>{window.removeEventListener('resize',place);window.removeEventListener('scroll',place,true);};
 },[open]);
 useEffect(()=>{
  if(!open)return;
  const timer=setTimeout(()=>search.current?.focus(),50);
  const outside=(event:PointerEvent)=>{if(!root.current?.contains(event.target as Node))setOpen(false);};
  document.addEventListener('pointerdown',outside);
  return()=>{clearTimeout(timer);document.removeEventListener('pointerdown',outside);};
 },[open]);
 useEffect(()=>{if(disabled)setOpen(false);},[disabled]);
 const close=()=>{setOpen(false);trigger.current?.focus();};
 function move(direction:number){
  const items=Array.from(root.current?.querySelectorAll<HTMLButtonElement>('[role=option]')||[]);
  const index=items.indexOf(document.activeElement as HTMLButtonElement);
  items[index<0?(direction>0?0:items.length-1):(index+direction+items.length)%items.length]?.focus();
 }
 return <div className="company-switcher" ref={root} onKeyDown={event=>{
  if(event.key==='Escape'&&open){event.preventDefault();event.stopPropagation();close();}
  if(open&&['ArrowDown','ArrowUp'].includes(event.key)){event.preventDefault();move(event.key==='ArrowDown'?1:-1);}
 }}>
  <button ref={trigger} type="button" className="company-switcher-trigger" aria-label={`Trocar empresa: ${selected?.name||'Escolher empresa'}`} aria-expanded={open} aria-haspopup="dialog" aria-controls={open?id:undefined} disabled={disabled} onClick={()=>{setOpen(value=>!value);setQuery('');}}>
   <span className="company-switcher-mark"><Building2 size={19}/></span>
   <span className="company-switcher-current"><small>{portfolio==='lumen'?'Carteira Lumen':'Empresa ativa'}{selected?.external_code&&<em>{selected.external_code}</em>}</small><strong title={selected?.name}>{selected?.name||'Escolha uma empresa'}</strong></span>
   <ChevronDown size={15} className="company-switcher-chevron"/>
  </button>
  {open&&<section id={id} className="company-switcher-menu" style={{position:'fixed',top:position.top,left:position.left,width:position.width}} role="dialog" aria-label="Selecionar empresa">
   <header><div><strong>Suas empresas</strong><small>Selecione onde deseja trabalhar</small></div><button type="button" className="icon" aria-label="Fechar empresas" onClick={close}><X size={16}/></button></header>
   <div className="company-portfolio" aria-label="Carteira de empresas"><button type="button" aria-pressed={portfolio==='all'} onClick={()=>onPortfolio('all')}>Todas as empresas</button><button type="button" aria-pressed={portfolio==='lumen'} onClick={()=>onPortfolio('lumen')}>Carteira Lumen</button></div>
   <label className="company-switcher-search"><Search size={15}/><input ref={search} type="search" placeholder="Buscar por nome, código ou CNPJ" aria-label="Buscar empresa" value={query} onChange={event=>setQuery(event.target.value)}/></label>
   <div className="company-switcher-list" style={{maxHeight:Math.min(370,position.height)}} role="listbox" aria-label="Empresas disponíveis">
    {results.map(company=><button type="button" role="option" aria-selected={company.id===selected?.id} key={company.id} onClick={()=>{onSelect(company.id);close();}}>
     <span className="company-option-code">{company.external_code||<Building2 size={15}/>}</span><span className="company-option-copy"><strong>{company.name}</strong><small>{company.tax_id||'Cadastro contábil'}</small></span>{company.id===selected?.id&&<Check size={17} className="company-option-check"/>}
    </button>)}
    {!results.length&&<div className="company-switcher-empty"><Building2 size={24}/><strong>Nenhuma empresa encontrada</strong><small>{query?'Tente outro nome, código ou CNPJ.':'Não há empresas nesta carteira.'}</small></div>}
   </div>
   <footer><span>{results.length} {results.length===1?'empresa disponível':'empresas disponíveis'}</span><span>↑ ↓ navegar · Esc fechar</span></footer>
  </section>}
 </div>;
}
