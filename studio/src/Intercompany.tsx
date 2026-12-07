import { useEffect, useRef, useState } from 'react';
import { ArrowLeftRight } from 'lucide-react';
import { api } from './api';
import { currency } from './domain';
import './intercompany.css';

export type Relation = {company:number;plan:number;workbook:number;current_credit:string;debit:string;credit:string;auto_create?:boolean};
export default function Intercompany({company,plan,companies,bank,period,value,onChange,onStatus}:any) {
  const [plans,setPlans]=useState<any[]>([]), [context,setContext]=useState<any>(null), [error,setError]=useState('');
  const [checking,setChecking]=useState(false);
  const latest=useRef({value,onChange,onStatus});latest.current={value,onChange,onStatus};
  const seen=useRef('');
  useEffect(()=>{
    let alive=true;const key=JSON.stringify([company,plan,bank,period]);
    if(!seen.current&&latest.current.value){seen.current=key;return;}
    seen.current=key;setError('');
    if(!bank.trim()||!period){setChecking(false);latest.current.onStatus(false,'');return;}
    setChecking(true);latest.current.onStatus(true,'');
    const timer=setTimeout(()=>{api('identify_payment_bank',{company,plan,bank_name:bank,period})
      .then(r=>{if(alive){latest.current.onChange(r.relation,r.credit);latest.current.onStatus(false,'');}})
      .catch(e=>{if(alive){setError(String(e));latest.current.onStatus(false,String(e));}})
      .finally(()=>{if(alive)setChecking(false);});},350);
    return ()=>{alive=false;clearTimeout(timer);};
  },[company,plan,bank,period]);
  useEffect(()=>{
    let alive=true;setPlans([]);setContext(null);setError('');
    if(!value?.company)return;
    api('plans',{company:value.company}).then(rows=>{if(alive)setPlans(rows);}).catch(e=>{if(alive)setError(String(e));});
    return ()=>{alive=false;};
  },[value?.company]);
  useEffect(()=>{
    let alive=true;setContext(null);setError('');
    if(!value?.company||!value?.plan)return;
    api('context',{company:value.company,plan:value.plan}).then(r=>{if(alive)setContext(r);}).catch(e=>{if(alive)setError(String(e));});
    return ()=>{alive=false;};
  },[value?.company,value?.plan]);
  const update=(patch:any)=>onChange({...value,...patch});
  const enable=()=>onChange({company:0,plan:0,workbook:0,current_credit:'786',debit:'789',credit:'131'});
  return <section className="intercompany-card">
    <div className="intercompany-heading"><ArrowLeftRight size={18}/><div><strong>{checking?'Identificando conta pagadora…':value?'Pagamento entre empresas identificado':'Conta de pagamento'}</strong>
      <small>{value ? `${companies.find((c:any)=>c.id===value.company)?.name || 'Selecione a pagadora'} · Crédito automático: ${value.current_credit || '—'} · Contrapartida: ${value.debit || '—'} / ${value.credit || '—'}` : 'A identificação ocorre automaticamente ao informar a conta.'}</small></div>
      <button type="button" disabled={checking} onClick={()=>value?onChange(null):enable()}>{value?'Desativar':'Configurar'}</button>
    </div>
    {error&&<p role="alert">{error}</p>}
    {value&&<details className="intercompany-settings" open={!value.company||!value.plan||(!value.workbook&&!value.auto_create)}><summary>Ajustar vínculo</summary><div className="intercompany-fields">
      <label>Empresa pagadora<select value={value.company} onChange={e=>update({company:Number(e.target.value),plan:0,workbook:0})}><option value={0}>Selecione a empresa</option>{companies.filter((c:any)=>c.id!==company).map((c:any)=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <label>Plano da pagadora<select value={value.plan} onChange={e=>update({plan:Number(e.target.value),workbook:0})}><option value={0}>Selecione o plano</option>{plans.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <label className="intercompany-wide">Planilha na pagadora · {period}<select value={value.workbook} onChange={e=>update({workbook:Number(e.target.value)})}><option value={0}>Selecione a planilha da mesma competência</option>{context?.workbooks.filter((b:any)=>b.period===period).map((b:any)=><option key={b.id} value={b.id}>{b.name}</option>)}</select></label>
      <label>Crédito na empresa atual<input value={value.current_credit} onChange={e=>update({current_credit:e.target.value})}/></label>
      <label>Débito na pagadora<input list="payer-accounts" value={value.debit} onChange={e=>update({debit:e.target.value})}/></label>
      <label>Crédito na pagadora (banco)<input list="payer-accounts" value={value.credit} onChange={e=>update({credit:e.target.value})}/></label>
      <datalist id="payer-accounts">{context?.accounts.filter((a:any)=>a.active&&a.verified&&a.kind==='analitica').map((a:any)=><option key={a.code} value={a.code}>{a.description}</option>)}</datalist>
      <small className="intercompany-wide">{value.auto_create?'A planilha deste mês será criada automaticamente na pagadora ao salvar.':'Destino identificado para a competência atual.'} As contas serão conferidas no plano de cada empresa.</small>
      {error&&<p role="alert" className="intercompany-wide">{error}</p>}
    </div></details>}
  </section>;
}
export function PayerPreview({relation,companies,amount,document}:any){
  if(!relation)return null;
  return <><h3>Prévia contábil — {companies.find((c:any)=>c.id===relation.company)?.name||'Empresa pagadora'}</h3>
    <table><thead><tr><th>Débito</th><th>Crédito</th><th className="numeric">Valor</th><th>Documento</th></tr></thead>
    <tbody><tr><td>{relation.debit||'—'}</td><td>{relation.credit||'—'}</td><td className="numeric">{currency(amount)}</td><td>{document||'—'}</td></tr></tbody></table></>;
}
