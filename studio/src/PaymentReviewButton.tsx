import {useState} from 'react';
import {CheckCircle2, Loader2} from 'lucide-react';

export default function PaymentReviewButton({id,reviewed,onChange}:{id:number;reviewed:boolean;onChange:()=>Promise<void>}){
 const [saving,setSaving]=useState(false);
 return <button type="button" className={'payment-review-toggle '+(reviewed?'is-reviewed':'')} disabled={saving}
  aria-label={(reviewed?'Marcar para revisar pagamento ':'Conferir pagamento ')+id}
  aria-pressed={reviewed} aria-busy={saving}
  title={reviewed?'Conferido. Clique para voltar à revisão.':'Marcar pagamento como conferido'}
  onClick={async()=>{if(saving)return;setSaving(true);try{await onChange();}finally{setSaving(false);}}}>
  {saving?<Loader2 size={14} className="review-spinner"/>:reviewed?<CheckCircle2 size={14}/>:<span className="status-dot"/>}
  {saving?'Salvando…':reviewed?'Conferido':'Revisar'}
 </button>;
}
