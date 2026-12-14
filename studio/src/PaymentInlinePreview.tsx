import {useEffect,useState} from 'react';
import {ChevronDown,Loader2,RefreshCw} from 'lucide-react';
import {api} from './api';
import {cents,currency} from './domain';
import './payment-inline-preview.css';

export function PaymentPreviewToggle({id,open,onToggle}:{id:number;open:boolean;onToggle:()=>void}){
 return <button type="button" className="payment-preview-toggle" aria-label={`${open?'Ocultar':'Ver'} lançamentos contábeis do pagamento ${id}`} title={open?'Ocultar prévia contábil':'Ver prévia contábil'} aria-expanded={open} aria-controls={`payment-preview-${id}`} onClick={onToggle}><ChevronDown size={16}/></button>;
}
export default function PaymentInlinePreview({id,scope,accounts}:{id:number;scope:{company:number;plan:number};accounts:Array<{code:string;description:string}>}){
 const [data,setData]=useState<any>(),[loading,setLoading]=useState(true),[error,setError]=useState(''),[retry,setRetry]=useState(0);
 useEffect(()=>{let live=true;setLoading(true);setError('');void api('payment_preview',{...scope,id}).then(value=>{if(live)setData(value);}).catch(e=>{if(live)setError(String(e));}).finally(()=>{if(live)setLoading(false);});return()=>{live=false;};},[scope.company,scope.plan,id,retry]);
 const names=new Map(accounts.map(a=>[a.code,a.description]));
 const totals=(side:string)=>data.parts.filter((p:any)=>p.side===side).reduce((sum:number,p:any)=>sum+cents(p.amount),0);
 return <tr className="payment-inline-preview-row"><td colSpan={7}><section id={`payment-preview-${id}`} className="payment-inline-preview" aria-label={`Lançamentos contábeis do pagamento ${id}`}>
  {loading?<p role="status"><Loader2 size={15} className="spin"/>Carregando prévia contábil…</p>:error?<p role="alert">{error}<button type="button" className="text-button" onClick={()=>setRetry(v=>v+1)}><RefreshCw size={13}/>Tentar novamente</button></p>:data&&<>
   <header><div><strong>Prévia contábil</strong><span>{data.form.supplier_name||'Sem fornecedor'}{data.form.document?` · NF ${data.form.document}`:''}</span></div><span>Conta pagadora <b>{data.form.bank_name||'Não informada'}</b></span></header>
   <div className="payment-inline-table"><table><thead><tr><th>Débito</th><th>Crédito</th><th>Descrição da conta</th><th>Documento / complemento</th><th className="numeric">Valor</th></tr></thead><tbody>{data.parts.map((p:any,i:number)=><tr key={i}><td className={p.side==='debit'?'preview-debit':''}>{p.side==='debit'?p.code:'—'}</td><td className={p.side==='credit'?'preview-credit':''}>{p.side==='credit'?p.code:'—'}</td><td>{names.get(p.code)||'Conta sem descrição no plano'}</td><td>{p.document||data.form.document||'—'}{p.name&&<small>{p.name}</small>}</td><td className="numeric">{currency(cents(p.amount))}</td></tr>)}</tbody></table></div>
   <footer><span>Valor pago <b>{currency(cents(data.form.amount))}</b></span><span>Total débitos <b>{currency(totals('debit'))}</b></span><span>Total créditos <b>{currency(totals('credit'))}</b></span></footer>
  </>}
 </section></td></tr>;
}
