import {ArrowUp,ArrowDown,ArrowUpDown} from 'lucide-react';
import './fiscal-sort.css';

export type FiscalSort='default'|'date_asc'|'date_desc'|'amount_asc'|'amount_desc';
export default function FiscalSortHeader({column,sort,busy,onChange}:{column:'date'|'amount';sort:FiscalSort;busy:boolean;onChange:(sort:FiscalSort)=>void}){
 const active=sort.startsWith(column+'_'),ascending=sort.endsWith('_asc');
 const next:FiscalSort=column==='date'?(active&&ascending?'date_desc':'date_asc'):(active&&!ascending?'amount_asc':'amount_desc');
 const label=column==='date'?'Data':'Valor';
 const hint=column==='date'?(next==='date_asc'?'mais antigas primeiro':'mais recentes primeiro'):(next==='amount_asc'?'menor para maior':'maior para menor');
 return <th aria-sort={active?(ascending?'ascending':'descending'):'none'}><span className="fiscal-sort-heading">{label}<button type="button" className={`fiscal-sort-button${active?' active':''}`} disabled={busy} aria-label={`Ordenar por ${label.toLowerCase()}: ${hint}`} title={`Ordenar por ${label.toLowerCase()}: ${hint}`} onClick={()=>onChange(next)}>{active?(ascending?<ArrowUp size={13}/>:<ArrowDown size={13}/>):<ArrowUpDown size={13}/>}</button></span></th>;
}
