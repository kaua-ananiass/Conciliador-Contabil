import {useEffect,useLayoutEffect,useState,type ComponentProps} from 'react';
import {createPortal} from 'react-dom';
import {AnimatePresence,motion,useReducedMotion} from 'motion/react';
import {PanelLeft} from 'lucide-react';
import {ImpostoSidebar} from './ImpostoSidebar';
import './imposto-history-drawer.css';

type Props=Omit<ComponentProps<typeof ImpostoSidebar>,'onCollapse'> & {open:boolean;onToggle:()=>void;onClose:()=>void};
export function ImpostoHistoryDrawer({open,onToggle,onClose,...props}:Props){
 const [top,setTop]=useState(84),reduced=useReducedMotion();
 useLayoutEffect(()=>{
  const header=document.querySelector('.topbar');
  const measure=()=>setTop(Math.max(0,Math.round(header?.getBoundingClientRect().bottom||0)));
  measure();const observer=new ResizeObserver(measure);if(header)observer.observe(header);
  window.addEventListener('resize',measure);window.addEventListener('scroll',measure,{passive:true});
  return()=>{observer.disconnect();window.removeEventListener('resize',measure);window.removeEventListener('scroll',measure);};
 },[]);
 useEffect(()=>{
  if(!open)return;
  const escape=(event:KeyboardEvent)=>{if(event.key==='Escape'){event.stopPropagation();onClose();requestAnimationFrame(()=>document.querySelector<HTMLButtonElement>('.imposto-history-toggle')?.focus());}};
  document.addEventListener('keydown',escape);return()=>document.removeEventListener('keydown',escape);
 },[open,onClose]);
 return createPortal(<>
  <button type="button" className="imposto-history-toggle icon" style={{top:top+18}} aria-label="Mostrar conversas" aria-expanded={open} aria-controls="imposto-history-panel" onClick={onToggle} data-open={open}><PanelLeft size={18}/></button>
  <AnimatePresence>
   {open&&<motion.div key="history-backdrop" className="imposto-history-backdrop" style={{top}} initial={{opacity:0}} animate={{opacity:1}} exit={{opacity:0}} transition={{duration:reduced?0:.2}} onClick={onClose} aria-hidden="true"/>}
   {open&&<motion.div key="history-panel" id="imposto-history-panel" className="imposto-history-dock" style={{top}} initial={reduced?false:{x:-24,opacity:0}} animate={{x:0,opacity:1}} exit={{x:-24,opacity:0}} transition={{duration:reduced?0:.25,ease:[.22,1,.36,1]}}>
    <ImpostoSidebar {...props} onCollapse={onClose} onNew={()=>{props.onNew();onClose();}} onSelect={id=>{props.onSelect(id);onClose();}}/>
   </motion.div>}
  </AnimatePresence>
 </>,document.body);
}
