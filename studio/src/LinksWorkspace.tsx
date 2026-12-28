import {useEffect,useRef,useState} from 'react';
import {Network,Search,RefreshCw} from 'lucide-react';
import PaymentLinkMap from './PaymentLinkMap';
import {api} from './api';
import './links-workspace.css';

export default function LinksWorkspace({company,plan,onOpen}:{company:number;plan:number;onOpen:React.ComponentProps<typeof PaymentLinkMap>['onOpen']}){
 const [rows,setRows]=useState<any[]>([]),[period,setPeriod]=useState(''),[query,setQuery]=useState(''),[loading,setLoading]=useState(false),[error,setError]=useState(''),[refresh,setRefresh]=useState(0);
 const root=useRef<HTMLElement>(null);
 useEffect(()=>{const position=()=>{if(root.current)root.current.style.setProperty('--links-top',`${root.current.getBoundingClientRect().top}px`);};position();window.addEventListener('resize',position);const observer=new ResizeObserver(position);const header=document.querySelector('.topbar');if(header)observer.observe(header);return()=>{window.removeEventListener('resize',position);observer.disconnect();};},[]);
 useEffect(()=>{let active=true;setRows([]);setError('');if(!company||!plan)return;setLoading(true);void api('list',{company,plan,workbook:0,all_months:true}).then(result=>{if(active)setRows(result.rows);}).catch(e=>{if(active)setError(String(e));}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[company,plan,refresh]);
 const normalize=(text:string)=>text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const visible=rows.filter(row=>(!period||row.period===period)&&normalize(`${row.supplier_name} ${row.document} ${row.bank_name}`).includes(normalize(query)));
 return <section ref={root} className="links-workspace" aria-label="Espaço de vínculos">
  <header className="links-workspace-toolbar"><h1><Network size={17}/>Vínculos</h1><select aria-label="Mês dos vínculos" value={period} onChange={e=>setPeriod(e.target.value)}><option value="">Todos os meses</option>{[...new Set(rows.map(row=>String(row.period)))].sort().reverse().map(value=><option key={value} value={value}>{value.split('-').reverse().join('/')}</option>)}</select><label><Search size={14}/><input aria-label="Buscar no mapa de vínculos" placeholder="Fornecedor, nota ou banco" value={query} onChange={e=>setQuery(e.target.value)}/></label><button className="icon" aria-label="Atualizar vínculos" disabled={loading} onClick={()=>setRefresh(value=>value+1)}><RefreshCw size={15} className={loading?'spin':''}/></button></header>
  {error&&<p className="links-workspace-status" role="alert">{error}</p>}
  {loading?<p className="links-workspace-status" role="status">Carregando pagamentos de todos os meses…</p>:<PaymentLinkMap company={company} plan={plan} rows={visible} onOpen={onOpen}/>}
 </section>;
}
