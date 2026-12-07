import {forwardRef,useImperativeHandle,useRef} from 'react';
import {CornerRightUp,Paperclip,X,FileText,Loader2} from 'lucide-react';
import type {Receipt} from '../receipt-files';
import {useAutoResizeTextarea} from '../hooks/use-auto-resize-textarea';
import './ai-input.css';

/** Adapted from the supplied AIInput, controlled so failed requests preserve the draft. */
export const AIInput=forwardRef<HTMLTextAreaElement,{
 value:string;onChange:(value:string)=>void;onSubmit:()=>void;disabled?:boolean;canSubmit:boolean;placeholder?:string;attachments?:Receipt[];readingFiles?:boolean;onFiles?:(files:File[])=>void;onRemoveFile?:(id:string)=>void;onOpenFiles?:()=>void;showAttachments?:boolean;fileAccept?:string;
}>(function AIInput({value,onChange,onSubmit,disabled=false,canSubmit,placeholder='Peça à Contia…',attachments=[],readingFiles=false,onFiles,onRemoveFile,onOpenFiles,showAttachments=true,fileAccept='.pdf,.png,.jpg,.jpeg'},ref){
 const {textareaRef}=useAutoResizeTextarea({value});
 const picker=useRef<HTMLInputElement>(null);
 useImperativeHandle(ref,()=>textareaRef.current!);
 return <form className={`imposto-ai-input ${value.trim()||attachments.length?'has-text':''} ${onFiles?'supports-files':''}`} onDragOver={event=>{if(onFiles&&!disabled){event.preventDefault();event.dataTransfer.dropEffect='copy';}}} onDrop={event=>{event.preventDefault();if(onFiles&&!disabled)onFiles(Array.from(event.dataTransfer.files));}} onSubmit={event=>{event.preventDefault();if(canSubmit&&!disabled)onSubmit();}}>
  {showAttachments&&!!attachments.length&&<div className="imposto-attachment-drafts">{attachments.map(file=><div className="imposto-attachment" key={file.id}>{file.mime.startsWith('image/')?<img src={file.dataUrl} alt={`Prévia de ${file.name}`}/>:<FileText size={24}/>}<span><strong>{file.name}</strong><small>{(file.size/1024).toFixed(0)} KB</small></span><button className="remove-attachment" type="button" aria-label={`Remover anexo ${file.name}`} disabled={disabled} onClick={()=>onRemoveFile?.(file.id)}><X size={12}/></button></div>)}</div>}
  {onFiles&&<><input ref={picker} type="file" multiple accept={fileAccept} disabled={disabled||readingFiles} hidden aria-label="Selecionar comprovantes" onChange={event=>{onFiles(Array.from(event.target.files||[]));event.target.value='';}}/><button className="attach-receipt" type="button" aria-label="Anexar comprovantes" title="Anexar arquivos" disabled={disabled||readingFiles} onClick={()=>onOpenFiles?onOpenFiles():picker.current?.click()}>{readingFiles?<Loader2 size={17} className="spin"/>:<Paperclip size={17}/>}</button></>}
  <textarea ref={textareaRef} value={value} onChange={event=>onChange(event.target.value)} placeholder={placeholder} rows={1} maxLength={20000} aria-label="Mensagem para a Contia" disabled={disabled} onKeyDown={event=>{
   if(event.key==='Enter'&&!event.shiftKey&&!event.nativeEvent.isComposing){event.preventDefault();if(canSubmit&&!disabled)onSubmit();}
  }}/>
  <button type="submit" aria-label="Enviar mensagem à Contia" title="Enviar · Enter" disabled={!canSubmit||disabled}><CornerRightUp size={18}/></button>
 </form>;
});
