import {Children,useEffect,useLayoutEffect,useRef,useState,type ReactNode} from 'react';
import {AnimatePresence,motion,useReducedMotion} from 'motion/react';
import {CalendarDays,Building2,Users,FileText,AlignLeft,Landmark,BadgeDollarSign,Check} from 'lucide-react';
import './works-wheel.css';

export const paymentStepLabels=['Data do pagamento','Empresa titular','Fornecedor','Número do documento','Descrição','Conta pagadora','Valor pago','Classificação contábil'];
const hints=['Quando este pagamento foi realizado?','A empresa selecionada já está preenchida.','Informe o fornecedor ou consulte as notas do Fiscal.','Número da nota ou boleto. Você pode deixar em branco.','Um complemento, como Parcela 1/3. Opcional.','De qual conta saiu o pagamento?','O valor efetivamente pago, incluindo os encargos.','Confira as partidas e o complemento histórico.'];
const icons=[CalendarDays,Building2,Users,FileText,AlignLeft,Landmark,BadgeDollarSign];

/** The reference drum geometry, controlled by validated payment steps. */
export function WorksWheel({index,children,summaries,busy=false,onNavigate}:{index:number;children:ReactNode;summaries:string[];busy?:boolean;onNavigate:(index:number)=>void}){
 const items=Children.toArray(children),reduced=useReducedMotion();
 const stage=useRef<HTMLDivElement>(null),deck=useRef<HTMLDivElement>(null),cards=useRef<(HTMLDivElement|null)[]>([]),turn=useRef(index),navigation=useRef({index,busy,onNavigate}),wheelLock=useRef(0),wheelDelta=useRef(0);
 navigation.current={index,busy,onNavigate};
 const [size,setSize]=useState({w:0,h:0}),[moving,setMoving]=useState(false);
 useLayoutEffect(()=>{const el=stage.current;if(!el)return;const read=()=>setSize({w:el.clientWidth,h:el.clientHeight});read();const observer=new ResizeObserver(read);observer.observe(el);return()=>observer.disconnect();},[]);
 // Focus in the commit phase so keystrokes already reach the next card while it turns.
 useLayoutEffect(()=>{
  if(busy)return;
  const selector=index===7?'.payment-wheel-final-content input:not([readonly]):not([disabled])':'.payment-wheel-front input:not([disabled]),.payment-wheel-front select:not([disabled])';
  stage.current?.querySelector<HTMLInputElement>(selector)?.focus({preventScroll:true});
 },[index,busy]);
 const narrow=size.w<850;
 const width=Math.min(size.h*(narrow?.32:.36)*1.55,size.w*(narrow?.78:.38),520),height=width/1.55,radius=height*2.22,depth=height*2.7;
 useEffect(()=>{
  if(!size.h)return;
  let frame=0,alive=true;const target=Math.min(index,6);setMoving(true);
  const draw=()=>{
   const gap=target-turn.current;
   turn.current=reduced||Math.abs(gap)<.001?target:turn.current+gap*.115;
   if(deck.current)deck.current.style.transform=`translateZ(${-radius}px)`;
   cards.current.forEach((card,i)=>{if(!card)return;const d=i-turn.current,angle=d*40,radians=angle*Math.PI/180,bow=-height*1.82*(1-Math.cos(radians));card.style.transform=`translateX(${bow}px) rotateX(${angle}deg) translateZ(${radius}px)`;card.style.opacity=Math.abs(d)>1.6?'0':String(i===index?1:.62);card.style.zIndex=String(Math.round(100-Math.abs(d)*10));});
   if(turn.current!==target)frame=requestAnimationFrame(draw);
   else if(alive)setMoving(false);
  };
  frame=requestAnimationFrame(draw);return()=>{alive=false;cancelAnimationFrame(frame);};
 },[index,radius,height,size.h,reduced,busy]);
 useEffect(()=>{
  const el=stage.current;if(!el)return;
  const wheel=(event:WheelEvent)=>{
   if(event.ctrlKey||navigation.current.index===7||(event.target as HTMLElement).closest('input,select,textarea,button,.supplier-popover,.document-results'))return;
   event.preventDefault();if(Date.now()<wheelLock.current)return;
   wheelDelta.current+=event.deltaY;if(Math.abs(wheelDelta.current)<65)return;
   const direction=wheelDelta.current>0?1:-1;wheelDelta.current=0;wheelLock.current=Date.now()+750;
   const current=navigation.current;if(!current.busy)current.onNavigate(Math.max(0,Math.min(7,current.index+direction)));
  };
  el.addEventListener('wheel',wheel,{passive:false});return()=>el.removeEventListener('wheel',wheel);
 },[]);
 return <section className={`payment-wheel ${index===7?'payment-wheel-final':''}`} aria-label="Etapas do lançamento">
  <header className="payment-wheel-progress"><div><span>ETAPA {index+1} DE {items.length}</span><AnimatePresence mode="wait" initial={false}><motion.h2 key={index} initial={{opacity:0,y:reduced?0:12}} animate={{opacity:1,y:0}} exit={{opacity:0,y:reduced?0:-12}} transition={{duration:reduced?0:.2}}>{paymentStepLabels[index]}</motion.h2></AnimatePresence><p>{hints[index]}</p></div></header>
  <nav className="payment-wheel-index" aria-label="Etapas do preenchimento">{paymentStepLabels.map((label,i)=><button type="button" key={label} disabled={busy||i>index+1} aria-current={i===index?'step':undefined} onClick={()=>onNavigate(i)}><span>{String(i+1).padStart(2,'0')}</span>{label}{i<index&&<Check size={10}/>}</button>)}</nav>
  <div className="payment-wheel-stage" ref={stage} style={{perspective:depth?`${depth}px`:undefined}}>
   <div ref={deck} className="payment-wheel-deck" aria-hidden={index===7}>
    {items.slice(0,7).map((content,i)=>{const Icon=icons[i],active=i===index;return <div key={i} ref={el=>{cards.current[i]=el;}} className={`payment-wheel-orbit-card ${active?'payment-wheel-front':''}`} aria-hidden={!active} inert={!active} style={{width,height,marginLeft:-width/2,marginTop:-height/2,opacity:0}}>
     <div className={`payment-wheel-surface ${active?'payment-wheel-face':''}`}>
      <div className="payment-wheel-card-label"><Icon size={20}/><span>{paymentStepLabels[i]}</span><small>{String(i+1).padStart(2,'0')}</small></div>
      {active?content:<div className="payment-wheel-card-value">{summaries[i]||paymentStepLabels[i]}</div>}
      <span className="payment-wheel-card-hint">{active?(i===1?'Confira e continue':'Enter para continuar'):(i<index?'Preenchido':'A seguir')}</span>
     </div>
    </div>;})}
   </div>
   {index===7&&<motion.div className="payment-wheel-final-content" initial={{opacity:0,y:reduced?0:16}} animate={{opacity:1,y:0}} transition={{duration:reduced?0:.38}}>{items[7]}</motion.div>}
  </div>
  <span className="payment-wheel-motion-status" aria-live="polite">{moving?'Mudando etapa':''}</span>
 </section>;
}
