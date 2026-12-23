import {useEffect,useRef,useState} from 'react';
import {FileText,Layers3,Download,X} from 'lucide-react';
import './export-payments.css';

export type ExportSelection={format:'excel'|'conciliador';range:'month'|'year'|'all';period:string;includeCompanyInstallments:boolean};
export default function ExportPaymentsDialog({period,busy,onClose,onExport}:{period:string;busy:boolean;onClose:()=>void;onExport:(selection:ExportSelection)=>void}){
 const ref=useRef<HTMLDialogElement>(null);
 const initial=/^\d{4}-\d{2}$/.test(period)?period:new Date().toISOString().slice(0,7);
 const [format,setFormat]=useState<ExportSelection['format']>('conciliador'),[range,setRange]=useState<ExportSelection['range']>('month'),[month,setMonth]=useState(initial),[year,setYear]=useState(initial.slice(0,4));
 const [includeInstallments,setIncludeInstallments]=useState(true);
 const canIncludeInstallments=format==='conciliador'&&range==='all';
 useEffect(()=>{ref.current?.showModal();return()=>ref.current?.close();},[]);
 const valid=range==='all'||(range==='month'?/^\d{4}-\d{2}$/.test(month):/^\d{4}$/.test(year));
 return <dialog ref={ref} className="export-payments-dialog" aria-label="Exportar lançamentos" onCancel={e=>{e.preventDefault();if(!busy)onClose();}}>
  <header><div><span className="eyebrow">SEUS LANÇAMENTOS, COM VOCÊ</span><h2>Exportar lançamentos</h2></div><button type="button" className="icon" aria-label="Fechar exportação" disabled={busy} onClick={onClose}><X size={18}/></button></header>
  <p>Escolha o formato e o período da empresa e do plano selecionados.</p>
  <div className="export-format-options" role="group" aria-label="Formato do arquivo">
   <button type="button" className={format==='conciliador'?'selected':''} aria-pressed={format==='conciliador'} onClick={()=>setFormat('conciliador')} disabled={busy}><Layers3 size={22}/><strong>Arquivo do Conciliador</strong><small>Abra em outro computador com contas, partidas e vínculos.</small><span>.conciliador</span></button>
   <button type="button" className={format==='excel'?'selected':''} aria-pressed={format==='excel'} onClick={()=>setFormat('excel')} disabled={busy}><FileText size={22}/><strong>Planilha Excel</strong><small>Consulte ou compartilhe os lançamentos em planilha.</small><span>.xlsx</span></button>
  </div>
  <div className="export-period-options"><label>Período<select aria-label="Período para exportar" value={range} onChange={e=>setRange(e.target.value as ExportSelection['range'])} disabled={busy}><option value="month">Um mês</option><option value="year">Um ano</option><option value="all">Todos os meses</option></select></label>
   {range==='month'&&<label>Mês<input type="month" aria-label="Mês para exportar" value={month} onChange={e=>setMonth(e.target.value)} disabled={busy}/></label>}
   {range==='year'&&<label>Ano<input type="number" aria-label="Ano para exportar" min="1900" max="9999" value={year} onChange={e=>setYear(e.target.value)} disabled={busy}/></label>}
  </div>
  {canIncludeInstallments&&<label className="export-installments-option"><input type="checkbox" checked={includeInstallments} onChange={e=>setIncludeInstallments(e.target.checked)} disabled={busy}/><span><strong>Incluir todos os parcelamentos da empresa</strong><small>Leva todas as parcelas cadastradas e seus pagamentos vinculados, de qualquer mês. Previsões continuam sem pagamento registrado.</small></span></label>}
  <p className="export-package-note">{format==='conciliador'?'Todas as partidas do período acompanham o arquivo, incluindo contrapartidas entre empresas e parcelas vinculadas.':'O Excel contém os lançamentos do período. Para reabrir no outro Conciliador, escolha o arquivo do programa.'}</p>
  <footer><button type="button" className="secondary" onClick={onClose} disabled={busy}>Cancelar</button><button type="button" className="primary" disabled={busy||!valid} onClick={()=>onExport({format,range,period:range==='month'?month:range==='year'?year:'',includeCompanyInstallments:canIncludeInstallments&&includeInstallments})}><Download size={16}/>{busy?'Exportando…':'Gerar arquivo'}</button></footer>
 </dialog>;
}
