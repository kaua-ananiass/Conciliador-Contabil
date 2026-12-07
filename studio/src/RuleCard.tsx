import {useState} from 'react';
import {ArrowLeft,ArrowUpRight,Building2,Check,Pencil,RotateCw,ShieldCheck,Trash2} from 'lucide-react';
export type Rule={id:number;contains:string;supplier_name:string;debit:string;credit:string;active:boolean};
type Props={rule:Rule;companyName:string;plan:number;busy:boolean;description:(code:string)=>string|undefined;onEdit:()=>void;onDelete:()=>void;onToggle:()=>void};
export default function RuleCard({rule,companyName,plan,busy,description,onEdit,onDelete,onToggle}:Props){
 const [flipped,setFlipped]=useState(false);
 const title=rule.supplier_name||rule.contains||`Regra ${rule.id}`;
 const badge=<span className="rule-status" data-active={rule.active}><i/>{rule.active?'Ativa':'Pausada'}</span>;
 const toggle=<button className="rule-toggle" role="switch" aria-label={`${rule.active?'Pausar':'Ativar'} regra ${rule.id}`} aria-checked={rule.active} disabled={busy} onClick={onToggle}><i/></button>;
 return <article className="rule-card rule-flip-card" data-active={rule.active} data-flipped={flipped} aria-label={`Regra ${rule.id}: ${title}`}>
  <div className="rule-card-rotator">
   <div className="rule-card-face rule-card-front" aria-hidden={flipped} inert={flipped}>
    <header className="rule-card-heading">{badge}<div><button className="icon" disabled={busy} aria-label={`Editar regra ${rule.id}`} onClick={onEdit}><Pencil size={14}/></button><button className="icon rule-delete" disabled={busy} aria-label={`Excluir regra ${rule.id}`} onClick={onDelete}><Trash2 size={14}/></button></div></header>
    <div className="rule-card-identity"><span className="rule-card-symbol">{rule.supplier_name?<Building2 size={17}/>:<ShieldCheck size={17}/>}</span><div><small>REGRA {String(rule.id).padStart(2,'0')}</small><h2 className="rule-card-title" title={title}>{title}</h2></div></div>
    <div className="rule-targets rule-card-compact-targets">{(['debit','credit'] as const).map(side=><div key={side}><span>{side==='debit'?'Débito':'Crédito'}</span><strong title={rule[side]}>{rule[side]||'Não alterar'}</strong></div>)}</div>
    <button className="rule-flip-trigger" aria-label={`Ver regra completa ${rule.id}`} aria-expanded={flipped} onClick={()=>setFlipped(true)}><RotateCw size={13}/><span>Ver regra completa</span><ArrowUpRight size={13}/></button>
    <footer className="rule-card-bottom"><small>Preenche campos vazios</small>{toggle}</footer>
   </div>
   <div className="rule-card-face rule-card-back" aria-hidden={!flipped} inert={!flipped}>
    <header className="rule-card-back-heading"><button className="rule-card-back-button" aria-label={`Voltar ao resumo da regra ${rule.id}`} onClick={()=>setFlipped(false)}><ArrowLeft size={14}/>Resumo</button>{badge}</header>
    <div className="rule-card-details" tabIndex={flipped?0:-1} aria-label={`Detalhes da regra ${rule.id}`}>
     <span className="rule-detail-eyebrow">CONDIÇÕES</span>
     <dl className="rule-detail-conditions">
      <div><dt>Fornecedor</dt><dd>{rule.supplier_name||'Qualquer fornecedor'}</dd></div>
      <div><dt>Conta pagadora contém</dt><dd>{rule.contains||'Qualquer conta pagadora'}</dd></div>
     </dl>
     {rule.contains&&rule.supplier_name&&<p className="rule-detail-match"><Check size={12}/>As duas condições devem corresponder.</p>}
     <span className="rule-detail-eyebrow">PREENCHER</span>
     <div className="rule-card-detail-targets">{(['debit','credit'] as const).map(side=><div key={side}><span>{side==='debit'?'Débito':'Crédito'}</span><strong>{rule[side]||'Não alterar'}</strong><small>{rule[side]?(description(rule[side])||'Descrição não disponível no plano'):'Mantém o valor preenchido.'}</small></div>)}</div>
     <p className="rule-detail-behavior">{rule.active?'Aplica apenas em campos vazios de novos pagamentos.':'Pausada: não preenche novos pagamentos.'} Lançamentos anteriores são preservados.</p>
     <div className="rule-detail-scope"><span>{companyName}</span><small>Plano {plan} · Regra #{rule.id}</small></div>
    </div>
    <footer className="rule-card-bottom"><button className="rule-card-edit" disabled={busy} aria-label={`Editar regra ${rule.id}`} onClick={onEdit}><Pencil size={13}/>Editar regra</button>{toggle}</footer>
   </div>
  </div>
 </article>;
}
