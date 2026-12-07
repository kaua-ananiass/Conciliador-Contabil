import {useEffect,useState} from 'react';
import {open} from '@tauri-apps/plugin-dialog';
import {RefreshCw,Link2,Upload,CheckCircle2} from 'lucide-react';
import {api} from './api';
import './lumen.css';

export type LumenStatus={configured:boolean;config?:any;clients:any[];wallet_company_ids:number[];last_sync:any};
export const emptyLumen:LumenStatus={configured:false,clients:[],wallet_company_ids:[],last_sync:null};
export default function LumenSettings({status,onUpdate,work,busy}:any){
 const [filter,setFilter]=useState(''),[onlyPending,setOnlyPending]=useState(false);
 const [config,setConfig]=useState<any>({base_url:'https://app.lumentax.com.br/api/v1',tenant_id:'',client_id:'',scope:'',page_size:25,client_secret:''});
 useEffect(()=>{if(status.config)setConfig({...status.config,client_secret:''});},[status.config]);
 const normalize=(value:string)=>value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
 const clients=status.clients.filter((c:any)=>(!onlyPending||!c.company_ids.length)&&normalize([c.name,c.trade_name,c.tax_id,c.external_id].join(' ')).includes(normalize(filter)));
 const run=(label:string,task:()=>Promise<void>)=>void work(label,task);
 return <section className="settings-block lumen-settings">
  <div className="section-title"><h2>Clientes Lumen Tax</h2><span className={'status '+(status.configured?'done':'')}>{status.configured?'Configurado':'Não configurado'}</span></div>
  <p>Sincronize a carteira e vincule clientes às empresas do Contábil pelo CPF/CNPJ. Os códigos dos dois sistemas permanecem separados.</p>
  <div className="connection-actions">
   <button type="button" className="secondary" disabled={busy||!status.configured} onClick={()=>run('Sincronizando clientes Lumen',async()=>onUpdate(await api('lumen_sync')))}><RefreshCw size={15}/>Sincronizar clientes</button>
   <button type="button" className="quiet" disabled={busy} onClick={()=>run('Importando configuração Lumen',async()=>{
    const path=await open({title:'Selecione o .env da integração Lumen',multiple:false,directory:false});
    if(typeof path==='string')onUpdate(await api('lumen_import_config',{path}));
   })}><Upload size={15}/>Importar configuração .env</button>
  </div>
  <small className="muted">O segredo é protegido pelo usuário atual do Windows. Tokens e o segredo não são devolvidos à interface.</small>
  <details className="lumen-config"><summary>{status.configured?'Alterar configuração':'Configurar manualmente'}</summary>
   <div className="settings-grid">
    {([['base_url','URL da API'],['tenant_id','Tenant ID'],['client_id','Client ID'],['scope','Escopo OAuth']] as const).map(([key,label])=><label className="field" key={key}><span>{label}</span><input value={config[key]} onChange={e=>setConfig({...config,[key]:e.target.value})}/></label>)}
    <label className="field"><span>Segredo OAuth {status.configured?'· deixe vazio para manter':''}</span><input type="password" autoComplete="new-password" value={config.client_secret} onChange={e=>setConfig({...config,client_secret:e.target.value})}/></label>
   </div>
   <button type="button" className="secondary" disabled={busy} onClick={()=>run('Salvando configuração Lumen',async()=>{onUpdate(await api('lumen_save_config',{config}));setConfig((c:any)=>({...c,client_secret:''}));})}>Salvar configuração</button>
  </details>
  {status.last_sync&&<p className="lumen-summary">{status.last_sync.status==='completed'?<CheckCircle2 size={14}/>:null}
   {status.last_sync.status==='completed'?`${status.last_sync.records} clientes · ${status.wallet_company_ids.length} ${status.wallet_company_ids.length===1?'empresa':'empresas'} na carteira`:status.last_sync.status==='failed'?'A última sincronização falhou; o catálogo anterior foi preservado.':'Sincronização iniciada.'}
   {status.last_sync.finished_at&&<span>· {new Date(status.last_sync.finished_at).toLocaleString('pt-BR')}</span>}
  </p>}
  {!!status.clients.length&&<details className="lumen-catalog"><summary>Conferir clientes e vínculos ({status.clients.length})</summary>
   <div className="lumen-tools"><input aria-label="Buscar cliente Lumen" placeholder="Nome ou CPF/CNPJ" value={filter} onChange={e=>setFilter(e.target.value)}/><label className="check"><input type="checkbox" checked={onlyPending} onChange={e=>setOnlyPending(e.target.checked)}/>Somente sem vínculo</label></div>
   <div className="table-wrap lumen-clients"><table><thead><tr><th>Cliente</th><th>Documento</th><th>Empresa no Contábil</th></tr></thead><tbody>
    {clients.map((c:any)=><tr key={c.id}><td><strong>{c.name}</strong><small>ID Lumen {c.external_id} · {c.status}{c.missing?' · Não visto na última leitura':''}</small></td><td>{c.tax_id}</td><td>
     {!c.candidates.length?<small>Sem empresa contábil com este documento.</small>:c.candidates.map((candidate:any)=>{
      const linked=c.company_ids.includes(candidate.id);
      return <div className="lumen-link" key={candidate.id}><span>{candidate.external_code} · {candidate.name}</span><button type="button" className="quiet" disabled={busy} onClick={()=>run(linked?'Removendo vínculo Lumen':'Vinculando cliente Lumen',async()=>onUpdate(await api('lumen_link',{client:c.id,company:candidate.id,remove:linked})))}><Link2 size={13}/>{linked?'Desvincular':'Vincular'}</button></div>;
     })}
    </td></tr>)}
   </tbody></table></div>
   {!clients.length&&<p className="muted">Nenhum cliente para este filtro.</p>}
  </details>}
 </section>;
}
