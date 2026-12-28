import {ChatGPTAccountDrawer} from './components/ChatGPTAccountDrawer';
import {useEffect,useRef,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {listen} from '@tauri-apps/api/event';
import {Plus,Settings2,Check,Paperclip,FileText,ShieldCheck,Loader2,X,ArrowUpRight,Trash2,LogOut} from 'lucide-react';
import {api} from './api';
import {isoToDate,type Company} from './domain';
import './guia.css';
import {AIInput} from './components/ui/ai-input';
import {ImpostoHistoryDrawer} from './components/ImpostoHistoryDrawer';
import {useImpostoChats,type Proposal} from './components/imposto-chats';
import FileUpload from './components/ui/file-upload';
import {ReceiptPreview} from './components/ReceiptPreview';
import {readUpload,saveReceipt,readReceipt,removeReceipt,removeChatReceipts,MAX_FILES,MAX_TOTAL_BYTES,type Receipt,type ReceiptMeta} from './components/receipt-files';
import {useChatFollow} from './components/hooks/use-chat-follow';
import './imposto-minimal.css';
import {ContiaMascot} from './components/ImpostoMascot';
import {ImpostoWelcome} from './components/ImpostoWelcome';
import {ContiaWorking} from './components/ContiaWorking';
import {AnimatedAnswer,type RequestStage} from './components/ImpostoResponse';
import {GuiaPaymentUpdatePreview} from './components/GuiaPaymentUpdatePreview';
import {GuiaConfigurationPreview,configurationTitles} from './components/GuiaConfigurationPreview';

type Props={company:Company|undefined;plan:number;connections:Record<string,{settings:unknown;password:string}>;onApplied:(result:any)=>Promise<void>;onViewPayment:(id:number)=>void;rulesMode?:boolean};
async function chatgpt(request:any):Promise<any>{
 const test=(window as any).__ADEN_GUIA_TEST;
 if(import.meta.env.DEV&&test)return test(request);
 return invoke('guia_chatgpt',{request});
}
export default function Contia({company,plan,connections,onApplied,onViewPayment,rulesMode=false}:Props){
 const key=`aden.guia.${company?.id||0}.${plan}${rulesMode?'.rules':''}`;
 const scopeKey=`${company?.id||0}.${plan}${rulesMode?'.rules':''}`;
 const {chat,chats,messages,setMessages,create,select,rename,remove,storageError}=useImpostoChats(scopeKey,key);
 const [sidebar,setSidebar]=useState(false),[attachments,setAttachments]=useState<Receipt[]>([]),[readingFiles,setReadingFiles]=useState(false);
 const [uploadOpen,setUploadOpen]=useState(false);
 const [queryStatus,setQueryStatus]=useState('');
 const drafts=useRef(new Map<string,{prompt:string;attachments:Receipt[]}>());
 const [prompt,setPrompt]=useState(''),[status,setStatus]=useState<any>({connected:false}),[models,setModels]=useState<any[]>([]),[model,setModel]=useState(localStorage.getItem('aden.guia.model')||'');
 const [thinking,setThinking]=useState(false),[stage,setStage]=useState<RequestStage>('context'),[latestReply,setLatestReply]=useState(''),[authBusy,setAuthBusy]=useState(''),[applying,setApplying]=useState(''),[error,setError]=useState(''),[settings,setSettings]=useState(false),[rules,setRules]=useState<any[]>([]),[showRules,setShowRules]=useState(false);
 const alive=useRef(true),requestId=useRef(''),input=useRef<HTMLTextAreaElement>(null);
 const {scrollRef,contentRef,followLatest}=useChatFollow(messages.length>0||thinking);
 const scope={company:company?.id,plan};
 const busy=thinking||!!applying||readingFiles||!!authBusy;
 const canSend=!!status.connected&&!!model&&!!(prompt.trim()||attachments.length)&&!busy&&!!company?.id&&!!plan;
 const uploadDisabled=busy||!company?.id||!plan;
 useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);

 useEffect(()=>{
  let closed=false;const unlisten:Array<()=>void>=[];
  if((window as any).__TAURI_INTERNALS__){
   void listen<{request_id:string;tool:string}>('guia-query',event=>{
    const labels:Record<string,string>={consultar_configuracoes:'Consultando as configurações atuais…',consultar_pagamentos:'Localizando os pagamentos…',consultar_notas:'Pesquisando notas no Fiscal…',consultar_fornecedores:'Identificando o fornecedor no Fiscal…',consultar_regras:'Conferindo regras desta empresa…',consultar_contas:'Pesquisando o plano de contas…',consultar_historico:'Consultando o histórico de lançamentos…'};
    if(event.payload.request_id===requestId.current&&alive.current)setQueryStatus(labels[event.payload.tool]||'Consultando os dados…');
   }).then(fn=>{if(closed)fn();else unlisten.push(fn);});
   void listen<{request_id:string;stage:RequestStage}>('guia-progress',event=>{
    if(event.payload.request_id===requestId.current&&alive.current&&['context','response','validation'].includes(event.payload.stage))setStage(current=>{
     const order:RequestStage[]=['context','response','validation','done'];
     return order.indexOf(event.payload.stage)>order.indexOf(current)?event.payload.stage:current;
    });
   }).then(fn=>{if(closed)fn();else unlisten.push(fn);});
  }
  return()=>{closed=true;unlisten.forEach(fn=>fn());};
 },[]);
 async function loadModels(){
  const preferred=localStorage.getItem('aden.guia.model')||model;
  setAuthBusy('models');setModel('');
  try{
  const result=await chatgpt({action:'models'});
  if(!alive.current)return;
  const offered=result.models||result.data||[];
  const listed=offered.some((item:any)=>item.visibility==='list')?offered.filter((item:any)=>item.visibility==='list'):offered.filter((item:any)=>item.visibility!=='hidden');
  const rows=listed.map((item:any)=>({id:item.slug||item.id,label:item.title||item.name||item.slug||item.id})).filter((item:any)=>item.id);
  setModels(rows);setModel(rows.some((item:any)=>item.id===preferred)?preferred:rows[0]?.id||'');
  }finally{if(alive.current)setAuthBusy('');}
 }
 async function loadRules(){if(company?.id&&plan){const rows=await api('guia_rules',scope);if(alive.current)setRules(rows);}}
 useEffect(()=>{
  if(!company?.id||!plan)return;
  void (async()=>{
   for(let attempt=0;attempt<100&&alive.current;attempt++){
    try{const value=await chatgpt({action:'status'});if(!alive.current)return;setStatus(value);if(value.connected)await loadModels();return;}
    catch(e){if(String(e).includes('em andamento')&&attempt<99){await new Promise(resolve=>setTimeout(resolve,300));continue;}throw e;}
   }
  })().catch(e=>{if(alive.current)setError(String(e));});
  void loadRules().catch(e=>{if(alive.current)setError(String(e));});
 },[]);
 async function auth(action:string,extra:any={}){
  if(authBusy||thinking)return;
  setAuthBusy(action);setError('');
  try{
   const result=await chatgpt({action,...extra});if(!alive.current)return;
   if(action==='usage')return;
   setStatus(result);
   if(result.connected)await loadModels();else{setModels([]);setModel('');}
   if(action==='logout'&&result.revoked===false)setError('A conexão local foi encerrada. A revogação remota não foi confirmada; confira os aplicativos autorizados no ChatGPT.');
  }catch(e){if(alive.current)setError(String(e));}
  finally{if(alive.current)setAuthBusy('');}
 }
 function switchChat(id?:string){
  if(thinking||applying||readingFiles||authBusy)return;
  drafts.current.set(chat.id,{prompt,attachments});
  if(id){select(id);const draft=drafts.current.get(id);setPrompt(draft?.prompt||'');setAttachments(draft?.attachments||[]);}else{create('chat');setPrompt('');setAttachments([]);}
  setError('');setLatestReply('');setUploadOpen(false);followLatest();
 }
 async function deleteChat(id:string){
  if(thinking||applying||readingFiles||authBusy||!window.confirm('Excluir esta conversa e seus anexos locais? Os lançamentos já aplicados serão mantidos.'))return;
  setReadingFiles(true);try{await removeChatReceipts(id,scopeKey);remove(id);drafts.current.delete(id);if(id===chat.id){setPrompt('');setAttachments([]);setError('');}}catch(e){setError(String(e));}finally{setReadingFiles(false);}
 }
 async function clearChat(){
  if(thinking||applying||readingFiles)return;
  setReadingFiles(true);try{await removeChatReceipts(chat.id,scopeKey);setMessages([]);setAttachments([]);drafts.current.delete(chat.id);}catch(e){setError(String(e));}finally{setReadingFiles(false);}
 }
 async function addFiles(files:File[]){
  if(thinking||readingFiles||authBusy||!company?.id||!plan||!files.length)return;
  if(attachments.length+files.length>MAX_FILES){setError('Anexe até 5 comprovantes por envio.');return;}
  if(attachments.reduce((sum,file)=>sum+file.size,0)+files.reduce((sum,file)=>sum+file.size,0)>MAX_TOTAL_BYTES){setError('Os anexos devem somar até 15 MB por envio.');return;}
  setReadingFiles(true);setError('');const saved:Receipt[]=[];
  try{const added=await Promise.all(files.map(file=>readUpload(file,scopeKey,chat.id)));for(const file of added){await saveReceipt(file);saved.push(file);}if(alive.current)setAttachments(current=>[...current,...added]);}
  catch(e){await Promise.all(saved.map(file=>removeReceipt(file.id).catch(()=>{})));if(alive.current)setError(String(e));}
  finally{if(alive.current)setReadingFiles(false);}
 }
 async function removeFile(id:string){
  if(thinking||readingFiles||authBusy)return;
  setAttachments(current=>current.filter(file=>file.id!==id));
  if(!messages.some(message=>message.attachments?.some(file=>file.id===id)))try{await removeReceipt(id);}catch(e){setError(String(e));}
 }
 async function send(override?:string,decision?:{ids:number[];use:boolean}){
  const text=override||prompt.trim()||(attachments.length?'Analise os comprovantes anexados e prepare uma proposta de pagamento com os valores e contas, incluindo juros quando identificados.':'');
  if(!text||thinking||authBusy||readingFiles||!status.connected||!model||!company?.id||!plan)return;
  const draftFiles=attachments;
  const metadata:ReceiptMeta[]=draftFiles.map(({id,name,mime,size})=>({id,name,mime,size}));
  const previousFiles=[...messages].reverse().find(m=>m.role==='user'&&m.attachments?.length)?.attachments||[];
  const history=messages.slice(-12).map(m=>({role:m.role,content:m.content.slice(0,4000)}));
  const id=crypto.randomUUID();requestId.current=id;
  followLatest();
  const ruleDecision=decision;
  setMessages(rows=>[...rows,{id:crypto.randomUUID(),role:'user',content:text,attachments:metadata,rule_decision:ruleDecision}]);setPrompt('');setAttachments([]);setUploadOpen(false);setThinking(true);setSidebar(false);setError('');setStage('context');setLatestReply('');
  try{
   const files=draftFiles.length?draftFiles:await Promise.all(previousFiles.map(file=>readReceipt(file,scopeKey,chat.id)));
   setQueryStatus('');
   const reply=await chatgpt({action:'chat',...scope,connections,rule_decision:ruleDecision,request_id:id,model,history,focus:'chat',rules_only:rulesMode,prompt:rulesMode?`TELA DE REGRAS: ajude a configurar regras de preenchimento. Prepare actions kind rule para criar; rule_update para editar ou pausar/ativar; rule_delete para excluir. Consulte consultar_configuracoes tipo regras para obter IDs e dados atuais. Nunca mande editar manualmente uma regra que pode ser alterada por essas acoes. Use contains para o trecho da conta pagadora e supplier_name para o fornecedor; debit e credit devem ser contas confirmadas do plano. Quando fornecedor e conta forem informados, ambas as condições se aplicam. Nunca prepare pagamentos nesta tela. Peça os dados que faltarem, sem supor códigos. Novas regras serao adicionadas automaticamente; edicoes e exclusoes mostram previa e aguardam Aplicar alteracoes.\nPEDIDO: ${text}`:text,attachments:files.map(({name,dataUrl})=>({name,dataUrl}))});
   if(!alive.current)return;
   if(rulesMode){
    for(const proposal of reply.proposals||[]){
     if(!['rule','rule_update','rule_delete'].includes(proposal.kind))throw Error('Esta tela permite gerenciar somente regras.');
     if(proposal.kind!=='rule')continue;
     if(proposal.status!=='pending')continue;
     try{const result=await api('guia_apply',{...scope,proposal_id:proposal.id,rules_only:true});proposal.status='applied';proposal.result=result;await onApplied(result);}
     catch(error){reply.errors=[...(reply.errors||[]),String(error)];}
    }
    if(!alive.current)return;
    await loadRules();
   }
   setQueryStatus('');setStage('done');
   if(!matchMedia('(prefers-reduced-motion: reduce)').matches)await new Promise(resolve=>setTimeout(resolve,550));
   if(!alive.current)return;
   const replyId=crypto.randomUUID();setLatestReply(replyId);setMessages(rows=>[...rows,{id:replyId,role:'assistant',content:reply.message,proposals:reply.proposals||[],errors:reply.errors||[],rule_choices:reply.rule_choices||[],completed:true}]);
  }catch(e){if(alive.current){setError(String(e));setPrompt(text);setAttachments(draftFiles);setUploadOpen(!!draftFiles.length);}}
  finally{if(alive.current){setThinking(false);input.current?.focus();}}
 }
 async function apply(proposal:Proposal){
  if(applying||thinking)return;setApplying(proposal.id);setError('');
  try{
   const result=await api('guia_apply',{...scope,proposal_id:proposal.id,rules_only:rulesMode});if(!alive.current)return;
   setMessages(rows=>rows.map(m=>({...m,proposals:m.proposals?.map(p=>p.id===proposal.id?{...p,status:'applied',result}:p)})));
   await onApplied(result);await loadRules();
  }catch(e){if(alive.current)setError(String(e));}
  finally{if(alive.current)setApplying('');}
 }
 async function dismiss(proposal:Proposal){
  if(applying)return;setApplying(proposal.id);
  try{await api('guia_dismiss',{...scope,proposal_id:proposal.id});if(alive.current)setMessages(rows=>rows.map(m=>({...m,proposals:m.proposals?.map(p=>p.id===proposal.id?{...p,status:'dismissed'}:p)})));}
  catch(e){if(alive.current)setError(String(e));}finally{if(alive.current)setApplying('');}
 }
 return <section className={`guia-shell imposto-minimal ${messages.length||thinking?'has-conversation':''}`} aria-label="Contia, sua assistente contábil inteligente">
  <div className="imposto-minimal-tools">
   {!status.connected&&<button className="quiet" disabled={!!authBusy||!company?.id||!plan} onClick={()=>void auth('login')}>{authBusy==='login'?<Loader2 size={14} className="spin"/>:<Plus size={14}/>}Conectar ChatGPT</button>}
   {status.connected&&<span className="imposto-connection" title="ChatGPT conectado"><i/>ChatGPT conectado</span>}
   <button className="icon" aria-label="Configurar conta da Contia" aria-expanded={settings} onClick={()=>setSettings(value=>!value)}><Settings2 size={16}/></button>
  </div>
  <ChatGPTAccountDrawer open={settings} onClose={()=>setSettings(false)}><section className="guia-account-panel" aria-label="Conta ChatGPT"><div><strong>{status.email||'Conecte sua conta do ChatGPT'}</strong><p>O uso segue a autorização e os limites disponíveis na sua conta.</p></div>
   {!!status.accounts?.length&&<label>Conta<select aria-label="Conta ChatGPT da Contia" disabled={!!authBusy||thinking} value={status.client_id||''} onChange={e=>void auth('select_account',{account_id:e.target.value})}>{status.accounts.map((account:any)=><option key={account.id} value={account.id}>{account.label}</option>)}</select></label>}
   {status.connected&&<label>Modelo<select aria-label="Modelo da Contia" value={model} disabled={thinking||!!authBusy} onChange={e=>{setModel(e.target.value);localStorage.setItem('aden.guia.model',e.target.value);}}>{models.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}</select></label>}
   <div className="guia-account-actions"><button className="secondary" disabled={!!authBusy||thinking} onClick={()=>void auth('login',{new_account:!!status.accounts?.length})}>Adicionar conta</button><button className="quiet" disabled={!!authBusy||thinking} onClick={()=>void auth('login')}>Reconectar</button><button className="quiet" disabled={!!authBusy||thinking} onClick={()=>void auth('usage')}>Ver uso</button>{status.connected&&<button className="quiet" disabled={!!authBusy||thinking} onClick={()=>void auth('logout')}><LogOut size={14}/>Desconectar</button>}</div>
   <div className="imposto-settings-rules"><button className="text-button" onClick={()=>{setShowRules(value=>!value);void loadRules().catch(e=>setError(String(e)));}} aria-expanded={showRules}>Regras desta empresa · {rules.filter(rule=>rule.active).length} ativas</button>{showRules&&<div className="guia-rules">{rules.length?rules.map(rule=><div key={rule.id}><strong>{rule.contains||rule.supplier_name}{!rule.active?' · inativa':''}</strong>{rule.contains&&rule.supplier_name&&<span>{rule.supplier_name}</span>}<span>D {rule.debit||'—'} · C {rule.credit||'—'}</span></div>):<p>Nenhuma regra cadastrada.</p>}</div>}</div>
   <p className="guia-privacy">Ao conversar, a empresa, o plano de contas, as regras e uma amostra de lançamentos recentes são enviados ao ChatGPT. As propostas só são salvas depois de aplicar.</p>
   {authBusy&&<p role="status">{authBusy==='login'?'Conclua o login no navegador.':'Aguarde, processando sua conta...'}{authBusy==='login'&&<button className="text-button" onClick={()=>void chatgpt({action:'cancel'}).catch(e=>setError(String(e)))}>Cancelar login</button>}</p>}
   {error&&<div className="guia-error" role="alert">{error}</div>}
  </section></ChatGPTAccountDrawer>
  {authBusy==='login'&&<div className="guia-login-note" role="status"><Loader2 size={16} className="spin"/>Conclua o login no navegador para voltar à Contia.<button className="text-button" onClick={()=>void chatgpt({action:'cancel'}).catch(e=>setError(String(e)))}>Cancelar login</button></div>}
  <div className="imposto-workspace">
   {!rulesMode&&<ImpostoHistoryDrawer open={sidebar} onToggle={()=>setSidebar(value=>!value)} onClose={()=>setSidebar(false)} chats={chats} active={chat.id} busy={busy} onNew={()=>switchChat()} onSelect={id=>switchChat(id)} onRename={rename} onDelete={id=>void deleteChat(id)}/>}
  <div className="imposto-stage" data-working={thinking}>
   <ContiaWorking active={thinking} stage={stage} queryStatus={queryStatus}/>
   <div className="imposto-input-area" inert={thinking} aria-hidden={thinking||undefined}>
    {!messages.length&&!thinking&&!uploadOpen&&!attachments.length&&<ImpostoWelcome paused={!!prompt.trim()} rulesMode={rulesMode}/>}
    {(uploadOpen||attachments.length>0)&&<div className="imposto-upload-panel"><FileUpload files={attachments} reading={readingFiles} disabled={uploadDisabled} compact={messages.length>0} onFiles={files=>void addFiles(files)} onRemove={id=>void removeFile(id)}/><button className="icon imposto-close-upload" aria-label="Ocultar área de anexos" onClick={()=>setUploadOpen(false)} disabled={attachments.length>0}><X size={13}/></button></div>}
    <AIInput ref={input} value={prompt} onChange={setPrompt} onSubmit={()=>void send()} disabled={uploadDisabled} canSubmit={canSend} attachments={attachments} readingFiles={readingFiles} onFiles={rulesMode?undefined:files=>void addFiles(files)} onRemoveFile={id=>void removeFile(id)} onOpenFiles={()=>setUploadOpen(value=>!value)} showAttachments={false} fileAccept=".pdf,.png,.jpg,.jpeg" placeholder={!company?.id||!plan?'Preparando o assistente…':!status.connected?'Conecte o ChatGPT para começar…':rulesMode?'Descreva o que deseja alterar nas regras…':'Peça à Contia…'}/>
    {status.connected&&!model&&!authBusy&&<button className="imposto-model-hint text-button" onClick={()=>setSettings(true)}>Selecione um modelo nas configurações</button>}
    <p className="imposto-files-hint" hidden={rulesMode}>PDF, PNG e JPG · até 5 arquivos de 5 MB (15 MB por envio). Anexos são enviados ao ChatGPT ao analisar ou enviar uma mensagem.</p>
    {storageError&&<div className="guia-error" role="alert">{storageError}</div>}
    {error&&<div className="guia-error" role="alert"><span>{error}</span><button className="icon" aria-label="Dispensar erro da Contia" onClick={()=>setError('')}><X size={15}/></button></div>}
   </div>
   {(messages.length>0||thinking)&&<div className="imposto-conversation" inert={thinking} aria-hidden={thinking||undefined}>
    <div className="guia-chat">
     <div className="guia-chat-toolbar"><ContiaMascot small state={thinking?'thinking':'idle'} activity={thinking?(stage==='response'&&!queryStatus?'writing':'searching'):'idle'}/><strong>Contia</strong><button className="icon" aria-label="Limpar conversa da Contia" disabled={thinking||!!applying} onClick={()=>void clearChat()}><Trash2 size={14}/></button></div>
     <div className="guia-messages" ref={scrollRef} role="log" aria-label="Conversa com a Contia"><div className="imposto-transcript" ref={contentRef}>
      {!messages.length&&!thinking&&<p className="imposto-dock-empty">Escreva seu pedido no campo de mensagem.</p>}
     {messages.map(message=><div className={'guia-message '+message.role} key={message.id}><span className="guia-message-author">{message.role==='assistant'&&<ContiaMascot small state={message.id===latestReply?'success':'idle'}/>}{message.role==='user'?'Você':'Contia'}</span>{message.role==='assistant'?<AnimatedAnswer text={message.content} animate={message.id===latestReply}/>:<div className="guia-message-content">{message.content}</div>}
      {!!message.attachments?.length&&<div className="imposto-sent-files">{message.attachments.map(file=><span key={file.id}><Paperclip size={12}/>{file.name}</span>)}</div>}
      {message.attachments?.filter(file=>file.mime.startsWith('image/')).map(file=><ReceiptPreview key={file.id} file={file} scope={scopeKey} chat={chat.id}/>)}
      {message.errors?.map((value,i)=><div className="guia-proposal-error" key={i}>Proposta não aplicada: {value}</div>)}
      {!!message.rule_choices?.length&&<div className="guia-rules imposto-rule-choices" aria-label="Regras encontradas">{message.rule_choices.map(rule=><div key={rule.id}><strong>{rule.supplier_name||rule.contains}</strong>{rule.supplier_name&&rule.contains&&<span>Conta pagadora contém {rule.contains}</span>}<span>Débito {rule.debit||'Não preencher'} · Crédito {rule.credit||'Não preencher'}</span><button className="secondary" disabled={busy} onClick={()=>void send(`Sim, quero usar a regra ${rule.id} (${rule.supplier_name||rule.contains}) para este lançamento.`,{ids:[rule.id],use:true})}>Usar esta regra</button></div>)}<button className="quiet" disabled={busy} onClick={()=>void send('Quero continuar este lançamento sem usar as regras sugeridas. Confirme comigo as contas se necessário.',{ids:message.rule_choices!.map(rule=>rule.id),use:false})}>Continuar sem regra</button></div>}
      {message.proposals?.map(proposal=><article className="guia-proposal" key={proposal.id}><div className="guia-proposal-title">{proposal.kind==='payment'?<FileText size={17}/>:<ShieldCheck size={17}/>}<strong>{configurationTitles[proposal.kind]|| (proposal.kind==='payment_update'?'Alterar pagamentos':proposal.kind==='payment'?'Novo pagamento':'Nova regra')}</strong><span>{proposal.status==='applied'?'Aplicado':proposal.status==='dismissed'?'Descartado':'Pronto para revisar'}</span></div>
       {configurationTitles[proposal.kind]?<GuiaConfigurationPreview proposal={proposal}/>:proposal.kind==='payment_update'?<GuiaPaymentUpdatePreview data={proposal.data}/>:proposal.kind==='payment'?<><div className="guia-payment-summary"><strong>{proposal.data.form.supplier_name}</strong><b>R$ {proposal.data.form.amount}</b></div><p>{isoToDate(proposal.data.form.payment_date)} · Competência {proposal.data.period} · {proposal.data.form.bank_name}</p>{proposal.data.form.document&&<p>Documento {proposal.data.form.document}</p>}<div className="guia-parts">{proposal.data.parts.map((part:any,i:number)=><div key={i}><span>{part.side==='debit'?'Débito':'Crédito'} · {part.code}</span><span>{part.name||part.document||'Partida contábil'}</span><strong>R$ {part.amount}</strong></div>)}</div></>:<><p>Quando: {proposal.data.contains?'conta pagadora contém “'+proposal.data.contains+'”':''}{proposal.data.contains&&proposal.data.supplier_name?' e ':''}{proposal.data.supplier_name?'fornecedor “'+proposal.data.supplier_name+'”':''}</p><div className="guia-rule-accounts"><span>Débito <b>{proposal.data.debit||'Não alterar'}</b></span><span>Crédito <b>{proposal.data.credit||'Não alterar'}</b></span></div><small>Preenche apenas contas vazias em novos pagamentos desta empresa.</small></>}
       <footer>{proposal.status==='pending'?<><span>Confira antes de aplicar.</span><button className="quiet" disabled={!!applying||thinking} onClick={()=>void dismiss(proposal)}>Descartar</button><button className="primary" disabled={!!applying||thinking} onClick={()=>void apply(proposal)}>{applying===proposal.id?<Loader2 size={14} className="spin"/>:<Check size={14}/>}Aplicar {(proposal.kind==='payment_update'||configurationTitles[proposal.kind])?'alterações':proposal.kind==='payment'?'pagamento':'regra'}</button></>:<span className="balanced"><Check size={14}/>{proposal.status==='applied'?'Salvo no Conciliador':'Proposta descartada'}</span>}{proposal.status==='applied'&&(proposal.kind==='payment'||proposal.kind==='payment_update')&&proposal.result?.id&&<button className="text-button" onClick={()=>onViewPayment(proposal.result.id)}>Ver lançamento <ArrowUpRight size={14}/></button>}</footer>
      </article>)}
     </div>)}
     </div>
     </div>
    </div>
   </div>}
  </div>
  </div>
 </section>;
}
