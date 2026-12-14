import {useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {ContiaMascot} from './ImpostoMascot';
import './contia-welcome.css';

export default function ContiaWelcome({onReveal,ready}:{onReveal:()=>void;ready:boolean}){
 const dialog=useRef<HTMLDialogElement>(null),character=useRef<HTMLDivElement>(null),[visible,setVisible]=useState(true),[leaving,setLeaving]=useState(false),[settled,setSettled]=useState(false),[complete,setComplete]=useState(false);
 const reveal=useRef(onReveal);reveal.current=onReveal;
 const reduced=useRef(typeof matchMedia!=='undefined'&&matchMedia('(prefers-reduced-motion: reduce)').matches);
 useEffect(()=>{dialog.current?.showModal();const timer=setTimeout(()=>setSettled(true),reduced.current?250:1500);return()=>{clearTimeout(timer);dialog.current?.close();delete document.documentElement.dataset.contiaFlight;};},[]);
 useEffect(()=>{if(!ready||!settled)return;setComplete(true);const timer=setTimeout(()=>setLeaving(true),reduced.current?0:400);return()=>clearTimeout(timer);},[ready,settled]);
 useEffect(()=>{
  if(!leaving)return;
  document.documentElement.dataset.contiaFlight='true';reveal.current();
  let cancelled=false,animation:Animation|undefined,rotation:Animation|undefined;
  const frame=requestAnimationFrame(()=>requestAnimationFrame(()=>{
   if(cancelled)return;
   const target=document.querySelector<HTMLElement>('.app .contia-welcome-identity>.contia-mascot')||document.querySelector<HTMLElement>('.app .guia-chat-toolbar>.contia-mascot');
   const source=character.current;
   const finish=()=>{if(cancelled)return;delete document.documentElement.dataset.contiaFlight;dialog.current?.close();setVisible(false);};
   if(reduced.current||!source){finish();return;}
   const from=source.getBoundingClientRect(),to=target?.getBoundingClientRect();
   const duration=1250;
   const mascot=source.querySelector<HTMLElement>('.contia-mascot');
   if(to&&mascot)rotation=mascot.animate([
    {transform:'perspective(900px) rotateY(0deg) rotateZ(0deg)',offset:0},
    {transform:'perspective(900px) rotateY(-40deg) rotateZ(-3deg)',offset:.22},
    {transform:'perspective(900px) rotateY(-310deg) rotateZ(2deg)',offset:.72},
    {transform:'perspective(900px) rotateY(-360deg) rotateZ(0deg)',offset:1},
   ],{duration,easing:'cubic-bezier(.4,0,.2,1)',fill:'forwards'});
   animation=source.animate(to?[{transform:'translate(0,0) scale(1)',opacity:1},{transform:`translate(${to.left-from.left}px,${to.top-from.top}px) scale(${to.width/from.width},${to.height/from.height})`,opacity:1}]:[{opacity:1},{opacity:0}],{duration,easing:'cubic-bezier(.4,0,.2,1)',fill:'forwards'});
   animation.onfinish=finish;
  }));
  return()=>{cancelled=true;cancelAnimationFrame(frame);animation?.cancel();rotation?.cancel();};
 },[leaving]);
 if(!visible)return null;
 return createPortal(<dialog ref={dialog} className={`contia-welcome${leaving?' is-leaving':''}`} aria-label="Boas-vindas ao Conciliador" onCancel={event=>{event.preventDefault();if(ready)setLeaving(true);}}>
  <div className="contia-welcome-scene">
   <div ref={character} className="contia-welcome-character"><ContiaMascot state="idle" activity="idle"/></div>
   <h1>Conciliador <span>Contábil</span></h1>
   <div className="contia-boot-progress" role="progressbar" aria-label="Carregando o Conciliador" aria-valuemin={0} aria-valuemax={100} aria-valuenow={complete?100:undefined} data-complete={complete}><span/></div>
  </div>
 </dialog>,document.body);
}
