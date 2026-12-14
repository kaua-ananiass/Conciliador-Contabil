import {useEffect,useRef,useState} from 'react';
import {AnimatePresence,motion,useReducedMotion} from 'motion/react';
import {Plus,Search,ShieldCheck,SlidersHorizontal,Pencil,Trash2,X,Check,Loader2,Bot} from 'lucide-react';
import {api} from './api';
import Contia from './Guia';
import RuleCard,{type Rule} from './RuleCard';
import type {Account,Company} from './domain';
import './rules-workspace.css';

type Data=Pick<Rule,'contains'|'supplier_name'|'debit'|'credit'>;
type Props={company:Company|undefined;plan:number;accounts:Account[];connections:Record<string,{settings:unknown;password:string}>};
const blank:Data={contains:'',supplier_name:'',debit:'',credit:''};
const normalize=(value:string)=>value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
export default function RulesWorkspace({company,plan,accounts,connections}:Props){
 const [rules,setRules]=useState<Rule[]>([]),[query,setQuery]=useState(''),[filter,setFilter]=useState('all'),[error,setError]=useState(''),[loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[editor,setEditor]=useState<Rule|'new'|null>(null),[data,setData]=useState<Data>(blank),[notice,setNotice]=useState('');
 const [rulePage,setRulePage]=useState(0),[pageDirection,setPageDirection]=useState(1),[turningPage,setTurningPage]=useState(false);
 const reducedMotion=useReducedMotion(),pageLock=useRef(false);
 const live=useRef(true),scope={company:company?.id,plan};
 async function load(){if(!company?.id||!plan){setLoading(false);return;}const rows=await api<Rule[]>('guia_rules',scope);if(live.current)setRules(rows);}
 useEffect(()=>{live.current=true;void load().catch(error=>{if(live.current)setError(String(error));}).finally(()=>{if(live.current)setLoading(false);});return()=>{live.current=false;};},[company?.id,plan]);
 async function work(task:()=>Promise<void>){if(busy)return;setBusy(true);setError('');try{await task();}catch(error){if(live.current)setError(String(error));}finally{if(live.current)setBusy(false);}}
 const available=accounts.filter(account=>account.active&&account.verified&&account.kind==='analitica');
 const filtered=rules.filter(rule=>(filter==='all'||rule.active===(filter==='active'))&&normalize(`${rule.contains} ${rule.supplier_name} ${rule.debit} ${rule.credit}`).includes(normalize(query)));
 const pageSize=2,pageCount=Math.max(1,Math.ceil(filtered.length/pageSize)),currentPage=Math.min(rulePage,pageCount-1);
 const visibleRules=filtered.slice(currentPage*pageSize,(currentPage+1)*pageSize);
 useEffect(()=>setRulePage(0),[query,filter,company?.id,plan]);
 function changeRulePage(next:number){
  if(pageLock.current||next<0||next>=pageCount||next===currentPage)return;
  pageLock.current=true;setTurningPage(true);setPageDirection(next>currentPage?1:-1);setRulePage(next);
 }
 function finishPageTransition(){pageLock.current=false;setTurningPage(false);}
 function edit(rule:Rule|'new'){setEditor(rule);setData(rule==='new'?{...blank}:{contains:rule.contains,supplier_name:rule.supplier_name,debit:rule.debit,credit:rule.credit});setError('');}
 const description=(code:string)=>accounts.find(account=>account.code===code)?.description;
 return <section className="rules-workspace">
  <header className="page-heading"><div><span className="eyebrow">SEU PREENCHIMENTO, AUTOMATIZADO</span><h1>Regras<span className="dot">.</span></h1><p>Defina uma vez. A Contia ajuda a manter tudo organizado.</p></div><button className="primary" disabled={!plan||busy} onClick={()=>edit('new')}><Plus size={16}/>Nova regra</button></header>
  {error&&<div className="guia-error" role="alert">{error}<button type="button" className="icon" aria-label="Fechar erro de regra" onClick={()=>setError('')}><X size={14}/></button></div>}
  {notice&&<div className="rules-notice" role="status"><Check size={14}/>{notice}<button className="icon" aria-label="Fechar aviso" onClick={()=>setNotice('')}><X size={13}/></button></div>}
  <div className="rules-layout">
   <section className="rules-library" aria-label="Regras cadastradas">
    <header><div><ShieldCheck size={17}/><strong>Suas regras</strong><span>{rules.length}</span></div><small>{rules.filter(rule=>rule.active).length} ativas nesta empresa</small></header>
    <label className="rules-search"><Search size={15}/><input value={query} onChange={event=>setQuery(event.target.value)} placeholder="Buscar fornecedor, conta ou código" aria-label="Buscar regra"/></label>
    <div className="rules-filters">{[['all','Todas'],['active','Ativas'],['inactive','Pausadas']].map(([value,label])=><button key={value} aria-pressed={filter===value} onClick={()=>setFilter(value)}>{label}</button>)}</div>
    <div className="rules-page-viewport" aria-busy={turningPage} inert={turningPage}>
    <AnimatePresence initial={false} mode="wait" custom={pageDirection}>
    <motion.div key={`${company?.id}:${plan}:${currentPage}`} className="rules-list" custom={pageDirection}
     variants={{
      enter:(direction:number)=>({x:reducedMotion?0:direction*48,opacity:reducedMotion?1:0,scaleX:reducedMotion?1:.97,scaleY:reducedMotion?1:1.02}),
      center:(direction:number)=>({x:reducedMotion?0:[direction*48,-direction*3,0],opacity:1,scaleX:reducedMotion?1:[.97,1.015,1],scaleY:reducedMotion?1:[1.02,.99,1],skewX:reducedMotion?0:[direction*1.2,-direction*.35,0],transition:{duration:reducedMotion?0:.46,ease:[.22,1,.36,1]}}),
      leave:(direction:number)=>({x:reducedMotion?0:-direction*44,opacity:0,scaleX:reducedMotion?1:1.025,scaleY:reducedMotion?1:.98,skewX:reducedMotion?0:-direction*1.2,transition:{duration:reducedMotion?0:.2,ease:[.4,0,1,1]}})
     }} initial="enter" animate="center" exit="leave" onAnimationComplete={definition=>{if(definition==='center')finishPageTransition();}}>

     {loading?<p className="rules-empty"><Loader2 className="spin" size={20}/>Carregando regras...</p>:!filtered.length?<div className="rules-empty"><SlidersHorizontal size={28}/><h2>{query?'Nenhuma regra encontrada':'Suas regras aparecem aqui'}</h2><p>Crie manualmente ou peça à Contia ao lado.</p></div>:visibleRules.map(rule=><RuleCard key={rule.id} rule={rule} companyName={company?.name||'Empresa atual'} plan={plan} busy={busy} description={description} onEdit={()=>edit(rule)}
       onDelete={()=>{if(window.confirm('Excluir esta regra? Os lançamentos existentes serão mantidos.'))void work(async()=>{await api('guia_rule_delete',{...scope,id:rule.id});await load();setNotice('Regra excluída.');});}}
       onToggle={()=>void work(async()=>{await api('guia_rule_toggle',{...scope,id:rule.id,active:!rule.active});await load();})}/>)}
    </motion.div>
    </AnimatePresence>
    </div>
    {pageCount>1&&<nav className="rules-pagination" aria-label="Páginas de regras"><button className="secondary" disabled={turningPage||currentPage===0} onClick={()=>changeRulePage(currentPage-1)}>Anterior</button><span>{currentPage+1} / {pageCount}</span><button className="secondary" disabled={turningPage||currentPage===pageCount-1} onClick={()=>changeRulePage(currentPage+1)}>Próxima</button></nav>}
   </section>
   <section className="rules-contia" aria-label="Contia para regras"><header><Bot size={17}/><div><strong>Configure com a Contia</strong><small>Crie, edite ou pause suas regras pelo chat.</small></div></header><p className="rules-example">“Altere o crédito da regra Empresa Beta para 786.”</p>
    <Contia company={company} plan={plan} connections={connections} rulesMode onApplied={async(result)=>{await load();setNotice(result.kind==='rule_delete'?'Regra excluída pela Contia.':result.kind==='rule_update'?'Regra atualizada pela Contia.':'Regra adicionada pela Contia.');}} onViewPayment={()=>{}}/>
   </section>
  </div>
  {editor&&<RuleEditor key={editor==='new'?'new':editor.id} accounts={available} data={data} setData={setData} editing={editor!=='new'} busy={busy} error={error} onClose={()=>{if(!busy)setEditor(null);}} onSave={()=>void work(async()=>{await api('guia_rule_save',{...scope,id:editor==='new'?undefined:editor.id,data});await load();setEditor(null);setNotice('Regra salva.');})}/>}
 </section>;
}
function RuleEditor({accounts,data,setData,editing,busy,error,onClose,onSave}:{accounts:Account[];data:Data;setData:(data:Data)=>void;editing:boolean;busy:boolean;error:string;onClose:()=>void;onSave:()=>void}){
 const ref=useRef<HTMLDialogElement>(null);
 useEffect(()=>{ref.current?.showModal();return()=>ref.current?.close();},[]);
 return <dialog ref={ref} className="rule-editor" aria-label={editing?'Editar regra':'Nova regra'} onCancel={event=>{event.preventDefault();onClose();}}><form onSubmit={event=>{event.preventDefault();onSave();}}><header><div><span className="eyebrow">PREENCHIMENTO AUTOMÁTICO</span><h2>{editing?'Editar regra':'Nova regra'}</h2></div><button type="button" className="icon" disabled={busy} aria-label="Fechar configuração de regra" onClick={onClose}><X size={17}/></button></header><p>Informe fornecedor, conta pagadora ou ambos. Escolha o débito, o crédito ou os dois.</p>
  <label>Fornecedor<input autoFocus value={data.supplier_name} maxLength={500} placeholder="Nome do fornecedor (opcional)" onChange={event=>setData({...data,supplier_name:event.target.value})}/></label>
  <label>Conta pagadora contém<input value={data.contains} maxLength={500} placeholder="Ex.: Empresa Alfa (opcional)" onChange={event=>setData({...data,contains:event.target.value})}/></label>
  <div className="rule-editor-accounts">{(['debit','credit'] as const).map(side=><label key={side}>{side==='debit'?'Conta débito':'Conta crédito'}<input aria-label={side==='debit'?'Conta débito':'Conta crédito'} list="rules-account-codes" value={data[side]} placeholder="Não alterar" onChange={event=>setData({...data,[side]:event.target.value})}/><small>{accounts.find(account=>account.code===data[side])?.description||'Deixe vazio para não preencher.'}</small></label>)}</div>
  <datalist id="rules-account-codes">{accounts.map(account=><option key={account.code} value={account.code}>{account.description}</option>)}</datalist>
  {error&&<p className="guia-error" role="alert">{error}</p>}<footer><button type="button" className="secondary" disabled={busy} onClick={onClose}>Cancelar</button><button className="primary" disabled={busy||(!data.contains.trim()&&!data.supplier_name.trim())||(!data.debit.trim()&&!data.credit.trim())}>{busy?<Loader2 size={14} className="spin"/>:<Check size={14}/>}Salvar regra</button></footer>
 </form></dialog>;
}
