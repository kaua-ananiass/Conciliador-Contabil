import {useRef,useState} from 'react';
import {AnimatePresence,motion,useReducedMotion} from 'motion/react';
import {UploadCloud,FileText,Trash2,Loader2,CheckCircle2,ImagePlus} from 'lucide-react';
import type {Receipt} from '../receipt-files';
import './file-upload.css';

/** Adapted from the supplied design. Ready means read and saved locally, never simulated upload. */
export default function FileUpload({files,imagesOnly=false,reading=false,disabled=false,compact=false,onFiles,onRemove}:{files:Receipt[];imagesOnly?:boolean;reading?:boolean;disabled?:boolean;compact?:boolean;onFiles:(files:File[])=>void;onRemove:(id:string)=>void}){
 const picker=useRef<HTMLInputElement>(null),depth=useRef(0),[dragging,setDragging]=useState(false),reduce=useReducedMotion();
 const choose=()=>{if(!disabled&&!reading)picker.current?.click();};
 return <section className={`file-upload ${compact?'compact':''}`} aria-label={imagesOnly?'Upload de imagens':'Upload de arquivos'}>
  <motion.div className={`file-upload-zone ${dragging?'dragging':''} ${disabled||reading?'disabled':''}`} role="button" tabIndex={disabled||reading?-1:0} aria-disabled={disabled||reading} aria-label={imagesOnly?'Solte imagens aqui ou selecione':'Solte arquivos aqui ou selecione'} onClick={choose} onKeyDown={event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();choose();}}}
   onDragEnter={event=>{event.preventDefault();if(!disabled&&!reading){depth.current++;setDragging(true);}}} onDragOver={event=>{event.preventDefault();event.dataTransfer.dropEffect=disabled||reading?'none':'copy';}} onDragLeave={event=>{event.preventDefault();depth.current=Math.max(0,depth.current-1);if(!depth.current)setDragging(false);}}
   onDrop={event=>{event.preventDefault();depth.current=0;setDragging(false);if(!disabled&&!reading)onFiles(Array.from(event.dataTransfer.files));}}
   animate={{scale:dragging&&!reduce?1.012:1}} transition={{duration:reduce?0:.2}}>
   <motion.span className="file-upload-symbol" animate={{y:dragging&&!reduce?[0,-6,0]:0}} transition={{duration:1.5,repeat:dragging&&!reduce?Infinity:0}}>{reading?<Loader2 size={compact?25:42} className="spin"/>:imagesOnly?<ImagePlus size={compact?25:42}/>:<UploadCloud size={compact?25:42}/>}</motion.span>
   <h3>{reading?'Preparando os arquivos…':dragging?'Solte aqui':files.length?'Adicionar mais arquivos':imagesOnly?'Arraste sua imagem para cá':'Arraste seus arquivos para cá'}</h3>
   <p>{reading?'Lendo e salvando neste computador':<>ou <span>selecione no computador</span></>}</p>
   <small>{imagesOnly?'PNG e JPG':'PDF, PNG e JPG'} · até 5 arquivos · 5 MB por arquivo</small>
  </motion.div>
  <input ref={picker} type="file" hidden multiple disabled={disabled||reading} aria-label={imagesOnly?'Selecionar imagens para análise':'Selecionar arquivos para análise'} accept={imagesOnly?'.png,.jpg,.jpeg':'.pdf,.png,.jpg,.jpeg'} onChange={event=>{onFiles(Array.from(event.target.files||[]));event.target.value='';}}/>
  <AnimatePresence initial={false}>{!!files.length&&<motion.div className="file-upload-list" initial={{opacity:0,y:reduce?0:8}} animate={{opacity:1,y:0}} exit={{opacity:0}}>
   <div className="file-upload-list-heading"><strong>{files.length} {files.length===1?'arquivo selecionado':'arquivos selecionados'}</strong><span>Prontos para análise</span></div>
   <AnimatePresence initial={false}>{files.map(file=><motion.article className="file-upload-card" key={file.id} layout={!reduce} initial={{opacity:0,y:reduce?0:12}} animate={{opacity:1,y:0}} exit={{opacity:0,y:reduce?0:-8}} transition={{duration:reduce?0:.2}}>
    {file.mime.startsWith('image/')?<img src={file.dataUrl} alt={`Prévia de ${file.name}`}/>:<span className="file-upload-document"><FileText size={23}/></span>}
    <div><strong>{file.name}</strong><small>{file.size>=1024*1024?`${(file.size/1024/1024).toFixed(1)} MB`:`${Math.ceil(file.size/1024)} KB`} · Salvo localmente</small><span className="file-upload-ready"><CheckCircle2 size={11}/>Pronto</span></div>
    <button type="button" className="icon" aria-label={`Remover anexo ${file.name}`} disabled={disabled||reading} onClick={()=>onRemove(file.id)}><Trash2 size={15}/></button>
   </motion.article>)}</AnimatePresence>
  </motion.div>}</AnimatePresence>
 </section>;
}
