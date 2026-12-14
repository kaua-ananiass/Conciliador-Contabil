import type {Proposal} from './imposto-chats';

export const configurationTitles:Partial<Record<Proposal['kind'],string>>={rule_update:'Alterar regra',rule_delete:'Excluir regra',bank:'Cadastrar conta pagadora',bank_update:'Alterar conta pagadora',workbook_update:'Renomear planilha'};
const labels:Record<string,string>={contains:'Conta pagadora contém',supplier_name:'Fornecedor',debit:'Débito',credit:'Crédito',active:'Estado',name:'Nome',bank:'Banco',agency:'Agência',number:'Número',notes:'Observações'};
const display=(key:string,value:unknown)=>key==='active'?(value?'Ativa':'Pausada'):String(value||'Não preencher');
export function GuiaConfigurationPreview({proposal}:{proposal:Proposal}){
 const {before,after,id}=proposal.data;
 const keys=Object.keys(after||before||{}).filter(key=>!before||!after||before[key]!==after[key]);
 return <section aria-label="Prévia de alteração da configuração">
  <p>{id?`Registro #${id}`:'Nova conta pagadora'}{before?.contains?` · ${before.contains}`:before?.name?` · ${before.name}`:''}</p>
  <div className="guia-parts">{keys.map(key=><div key={key}><span>{labels[key]||key}</span>{before&&<span><s>{display(key,before[key])}</s></span>}{after&&<strong>{before?'→ ':''}{display(key,after[key])}</strong>}</div>)}</div>
  <small>{proposal.kind==='rule_delete'?'A regra será excluída. Os pagamentos existentes serão preservados.':proposal.kind==='workbook_update'?'Somente o nome será alterado; competência e lançamentos serão preservados.':'Somente os campos acima serão alterados. Pagamentos já salvos não serão modificados por esta configuração.'}</small>
 </section>;
}
