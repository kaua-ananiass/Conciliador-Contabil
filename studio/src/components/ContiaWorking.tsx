import {AnimatePresence,motion,useReducedMotion} from 'motion/react';
import {Check,Loader2} from 'lucide-react';
import {ContiaMascot} from './ImpostoMascot';
import type {RequestStage} from './ImpostoResponse';
import './contia-working.css';

const steps=[
 {id:'context',label:'Entendendo seu pedido',detail:'Consultando os dados e o contexto da empresa.'},
 {id:'response',label:'Preparando a resposta',detail:'Organizando as informações para ajudar você.'},
 {id:'validation',label:'Conferindo os detalhes',detail:'Verificando as propostas antes de apresentar.'},
] as const;
/** Operational summaries from actual request stages, never invented reasoning. */
export function ContiaWorking({active,stage,queryStatus}:{active:boolean;stage:RequestStage;queryStatus:string}){
 const reduced=useReducedMotion(),current=stage==='done'?3:Math.max(0,steps.findIndex(step=>step.id===stage));
 const done=stage==='done',label=done?'Tudo pronto':queryStatus||steps[current]?.label,detail=done?'Vou mostrar a resposta para você.':queryStatus?'Buscando as informações necessárias para o seu pedido.':steps[current]?.detail;
 return <AnimatePresence>{active&&<motion.section key="contia-working" className="contia-working" role="status" aria-live="polite" aria-label="Contia trabalhando" data-stage={stage} initial={reduced?false:{opacity:0,y:14}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-8}} transition={{duration:reduced?0:.45,ease:[.22,1,.36,1]}}>
  <div className="contia-working-pair">
   <motion.div className="contia-working-character" initial={reduced?false:{scale:.88,y:14}} animate={{scale:1,y:0}} transition={{duration:reduced?0:.7,ease:[.22,1,.36,1]}}>
    <ContiaMascot state={done?'success':stage==='response'?'responding':'thinking'} activity={done?'idle':stage==='response'&&!queryStatus?'writing':'searching'}/>
   </motion.div>
   <div className="contia-working-copy">
    <span className="contia-working-eyebrow"><i data-done={done}/>{done?'CONCLUÍDO':'CONTIA EM AÇÃO'}</span>
    <div className="contia-working-description"><AnimatePresence mode="wait" initial={false}><motion.div key={label} initial={reduced?false:{opacity:0,y:6,filter:'blur(2px)'}} animate={{opacity:1,y:0,filter:'blur(0px)'}} exit={{opacity:0,y:-4}} transition={{duration:reduced?0:.25}}><h2>{label}</h2><p>{detail}</p></motion.div></AnimatePresence></div>
    <ol className="contia-working-steps" aria-label="Etapas da tarefa">{steps.filter((_,index)=>index<=current).map((step,index)=><motion.li key={step.id} initial={reduced?false:{opacity:0,y:5}} animate={{opacity:1,y:0}} transition={{duration:reduced?0:.3}} data-state={index<current?'done':'active'}>{index<current?<Check size={13}/>:<Loader2 size={13} className="contia-working-spinner"/>}<span>{step.label}</span></motion.li>)}</ol>
   </div>
  </div>
 </motion.section>}</AnimatePresence>;
}
