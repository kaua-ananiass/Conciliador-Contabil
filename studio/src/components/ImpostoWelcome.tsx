import {useEffect,useState} from 'react';
import {AnimatePresence,motion,useReducedMotion} from 'motion/react';
import './imposto-welcome.css';
import {ContiaMascot,type ContiaActivity} from './ImpostoMascot';

const activities:ContiaActivity[]=['idle','organizing','searching','writing'];
const phrases=[
 'O que vamos fazer hoje?',
 'Vamos organizar seus pagamentos?',
 'Tem um comprovante para analisar?',
 'Qual será o próximo lançamento?',
];
export function ImpostoWelcome({paused=false,rulesMode=false}:{paused?:boolean;rulesMode?:boolean}){
 const reduced=useReducedMotion(),[index,setIndex]=useState(0);
 useEffect(()=>{
  if(reduced||paused)return;
  const timer=setInterval(()=>{if(document.visibilityState==='visible')setIndex(current=>(current+1)%phrases.length);},5200);
  return()=>clearInterval(timer);
 },[reduced,paused]);
 return <motion.div className="imposto-welcome" initial={reduced?false:{opacity:0,y:10}} animate={{opacity:1,y:0}} transition={{duration:.65,ease:[.22,1,.36,1]}}>
  <div className="contia-welcome-identity"><ContiaMascot activity={activities[index]}/><strong>Contia</strong><p>Sua assistente contábil inteligente.</p></div>
  <h2 aria-label="O que vamos fazer hoje?">
   <AnimatePresence mode="wait" initial={false}>
    <motion.span key={index} aria-hidden="true" initial={reduced?false:{opacity:0,y:10,filter:'blur(4px)'}} animate={{opacity:1,y:0,filter:'blur(0px)'}} exit={reduced?undefined:{opacity:0,y:-8,filter:'blur(3px)'}} transition={{duration:.48,ease:[.22,1,.36,1]}}>{rulesMode?['Qual regra vamos criar?','Para qual fornecedor?','Qual conta devemos preencher?','Vamos organizar suas regras?'][index]:phrases[index]}</motion.span>
   </AnimatePresence>
  </h2>
 </motion.div>;
}
