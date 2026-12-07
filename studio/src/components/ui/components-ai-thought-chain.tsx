import {createContext,useContext,useState,type ReactNode} from 'react';
import {AnimatePresence,motion,useReducedMotion} from 'motion/react';
import * as Collapsible from '@radix-ui/react-collapsible';
import {Check,ChevronDown,Circle,Loader2} from 'lucide-react';
import './thought-chain.css';

export type ThoughtStatus='done'|'active'|'pending';
const StepContext=createContext<{status:ThoughtStatus;open:boolean}>({status:'pending',open:false});
/** Adapted from the supplied compound component, scoped to the app's design tokens. */
export function ThoughtChain({children,label='Etapas da solicitação'}:{children:ReactNode;label?:string}){
 return <div className="thought-chain" aria-label={label}>{children}</div>;
}
export function ThoughtChainStep({status='pending',defaultOpen=false,children}:{status?:ThoughtStatus;defaultOpen?:boolean;children:ReactNode}){
 const [open,setOpen]=useState(defaultOpen);
 return <StepContext.Provider value={{status,open}}><Collapsible.Root className={`thought-step ${status}`} open={open} onOpenChange={setOpen}>
  <span className="thought-status" aria-label={status==='done'?'Concluído':status==='active'?'Em andamento':'Aguardando'}>{status==='done'?<Check size={12}/>:status==='active'?<Loader2 size={12} className="spin"/>:<Circle size={8}/>}</span>{children}
 </Collapsible.Root></StepContext.Provider>;
}
export function ThoughtChainTrigger({children}:{children:ReactNode}){
 const {status,open}=useContext(StepContext);
 return <Collapsible.Trigger className="thought-trigger"><span>{children}</span>{status==='active'&&<span className="thought-badge">Em andamento</span>}<ChevronDown size={12} style={{transform:open?'rotate(180deg)':undefined}}/></Collapsible.Trigger>;
}
export function ThoughtChainContent({children}:{children:ReactNode}){
 const {open}=useContext(StepContext),reduced=useReducedMotion();
 return <AnimatePresence initial={false}>{open&&<Collapsible.Content forceMount asChild><motion.div className="thought-content" initial={{height:0,opacity:0}} animate={{height:'auto',opacity:1}} exit={{height:0,opacity:0}} transition={{duration:reduced?0:.22}}>{children}</motion.div></Collapsible.Content>}</AnimatePresence>;
}
export function ThoughtChainItem({children}:{children:ReactNode}){return <p className="thought-item">{children}</p>;}
