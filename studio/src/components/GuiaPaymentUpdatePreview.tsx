import {ArrowRight} from 'lucide-react';
import {isoToDate} from '../domain';
import './guia-payment-updates.css';
export function GuiaPaymentUpdatePreview({data}: {data:any}){
 return <section className="guia-payment-updates" aria-label="Prévia de alterações dos pagamentos"><header><strong>{data.count} pagamento(s) existente(s)</strong><span>Correção em lote · não cria pagamentos</span></header>
  <div className="guia-update-items">{data.items.map((item:any)=>{
   const before=item.before,after=item.after;
   return <article key={item.id}><div><strong>#{item.id} · {before.form.supplier_name}</strong><small>{isoToDate(before.form.payment_date)} · {before.form.document||'Sem documento'} · {before.form.bank_name}</small></div>
    {Object.entries(after.form).filter(([key,value])=>before.form[key]!==value).map(([key,value])=><p key={key}><span>{({payment_date:'Data',supplier_name:'Fornecedor',document:'Documento',description:'Descrição',bank_name:'Conta pagadora',amount:'Valor pago',internal_comment:'Comentário',reviewed:'Conferido'} as Record<string,string>)[key]||key}</span><del>{String(before.form[key])}</del><ArrowRight size={12}/><b>{String(value)}</b></p>)}
    {after.parts.map((part:any,index:number)=>{const old=before.parts[index];if(JSON.stringify(part)===JSON.stringify(old))return null;return <p key={index}><span>Partida {index+1} · {part.side==='credit'?'Crédito':'Débito'}</span><del>{old?.code||'—'} · R$ {old?.amount||'—'}</del><ArrowRight size={12}/><b>{part.code} · R$ {part.amount}</b></p>;})}
    <small>Valor pago: R$ {after.form.amount} · Débitos e créditos conferidos</small>
   </article>;
  })}</div>
  {!!data.skipped?.length&&<p className="guia-updates-skipped">{data.skipped.length} pagamento(s) sem mudança: não possuem a conta de origem ou já estão corretos.</p>}
 </section>;
}
