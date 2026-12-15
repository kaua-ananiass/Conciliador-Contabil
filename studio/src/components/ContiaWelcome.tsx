import {useEffect,useId,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {ContiaMascot} from './ImpostoMascot';
import './contia-welcome.css';

export default function ContiaWelcome({onReveal,ready}:{onReveal:()=>void;ready:boolean}){
 const waterId=`contia-water-${useId().replace(/:/g,'')}`;
 const overlay=useRef<HTMLDivElement>(null),character=useRef<HTMLDivElement>(null),water=useRef<SVGSVGElement>(null),[visible,setVisible]=useState(true),[greeting,setGreeting]=useState(false),[leaving,setLeaving]=useState(false),[settled,setSettled]=useState(false),[complete,setComplete]=useState(false);
 const reveal=useRef(onReveal);reveal.current=onReveal;
 const reduced=useRef(typeof matchMedia!=='undefined'&&matchMedia('(prefers-reduced-motion: reduce)').matches);
 useEffect(()=>{
  if(!visible)return;
  const app=document.querySelector<HTMLElement>('.app'),wasInert=app?.inert;
  const focused=document.activeElement instanceof HTMLElement?document.activeElement:null;
  if(app)app.inert=true;
  overlay.current?.focus({preventScroll:true});
  const timer=setTimeout(()=>setSettled(true),reduced.current?250:1500);
  return()=>{clearTimeout(timer);if(app)app.inert=wasInert??false;focused?.focus({preventScroll:true});delete document.documentElement.dataset.contiaFlight;};
 },[visible]);
 useEffect(()=>{if(!ready||!settled)return;setComplete(true);const timer=setTimeout(()=>reduced.current?setLeaving(true):setGreeting(true),reduced.current?0:400);return()=>clearTimeout(timer);},[ready,settled]);
 useEffect(()=>{
  if(!greeting)return;
  const mascot=character.current?.querySelector<HTMLElement>('.contia-mascot');
  if(!mascot||reduced.current){setLeaving(true);return;}
  const animations:Animation[]=[];
  const approach=mascot.animate([
   {transform:'translateY(0px) rotate(0deg) scale(1,1)',offset:0},
   {transform:'translateY(3px) rotate(1deg) scale(1.04,.98)',offset:.14},
   {transform:'translateY(36px) rotate(-4deg) scale(1.82,1.68)',offset:.43},
   {transform:'translateY(32px) rotate(-2deg) scale(1.78,1.69)',offset:.75},
   {transform:'translateY(28px) rotate(-2deg) scale(1.72,1.66)',offset:1},
  ],{duration:1100,easing:'cubic-bezier(.22,1,.36,1)',fill:'forwards'});
  animations.push(approach);
  const eye=mascot.querySelectorAll<SVGElement>('.contia-eye')[1];
  if(eye)animations.push(eye.animate([
   {transform:'scaleY(1)',offset:0},
   {transform:'scaleY(.08)',offset:.3},
   {transform:'scaleY(.08)',offset:.55},
   {transform:'scaleY(1)',offset:1},
  ],{delay:500,duration:380,easing:'ease-in-out',fill:'backwards'}));
  const smile=mascot.querySelector<SVGElement>('.contia-happy-smile');
  const neutral=mascot.querySelector<SVGElement>('.contia-smile');
  if(smile)animations.push(smile.animate([{opacity:0},{opacity:1,offset:.3},{opacity:1,offset:.7},{opacity:0}],{delay:440,duration:540,easing:'ease-in-out'}));
  if(neutral)animations.push(neutral.animate([{opacity:1},{opacity:0,offset:.3},{opacity:0,offset:.7},{opacity:1}],{delay:440,duration:540,easing:'ease-in-out'}));
  approach.onfinish=()=>setLeaving(true);
  return()=>{approach.onfinish=null;animations.forEach(animation=>animation.cancel());};
 },[greeting]);
 useEffect(()=>{
  if(!leaving)return;
  document.documentElement.dataset.contiaFlight='true';reveal.current();
  let cancelled=false,animation:Animation|undefined,rotation:Animation|undefined,ledger:Animation|undefined,waveFrame=0;
  const frame=requestAnimationFrame(()=>requestAnimationFrame(()=>{
   if(cancelled)return;
   const target=Array.from(document.querySelectorAll<HTMLElement>('.app .contia-welcome-identity>.contia-mascot,.app .guia-chat-toolbar>.contia-mascot')).find(element=>{const rect=element.getBoundingClientRect();return rect.width>0&&rect.height>0;});
   const source=character.current;
   const finish=()=>{if(cancelled)return;delete document.documentElement.dataset.contiaFlight;setVisible(false);};
   if(reduced.current||!source){finish();return;}
   const from=source.getBoundingClientRect(),to=target?.getBoundingClientRect();
   // Keep the flight origin in viewport coordinates. A responsive flex/grid
   // must not move or resize this same element underneath its animation.
   Object.assign(source.style,{position:'fixed',left:`${from.left}px`,top:`${from.top}px`,width:`${from.width}px`,height:`${from.height}px`,margin:'0',transformOrigin:'0 0'});
   const duration=1450;
   const updateDestination=()=>{
    const destination=target?.getBoundingClientRect();
    const effect=animation?.effect;
    if(!destination||!(effect instanceof KeyframeEffect))return;
    effect.setKeyframes([
     {transform:'translate(0,0) scale(1)',opacity:1},
     {transform:`translate(${destination.left-from.left}px,${destination.top-from.top}px) scale(${destination.width/from.width},${destination.height/from.height})`,opacity:1},
    ]);
   };
   const surface=water.current;
   if(surface){
    const start=performance.now();
    const hole=surface.querySelector('.contia-water-hole');
    const sheen=surface.querySelector('.contia-water-sheen');
    const rim=surface.querySelector('.contia-water-rim');
    const echo=surface.querySelector('.contia-water-echo');
    const ease=(t:number)=>t*t*(3-2*t);
    const drawWave=(now:number)=>{
     if(cancelled)return;
     updateDestination();
     const progress=Math.min(1,Math.max(0,(now-start)/duration));
     const reach=Math.hypot(surface.clientWidth*.5,surface.clientHeight*.55)+32;
     const radius=reach*ease(progress);
     // Animate SVG attributes directly: WebView2 need not interpolate CSS r.
     hole?.setAttribute('r',String(radius));
     sheen?.setAttribute('r',String(radius*1.025));
     rim?.setAttribute('r',String(radius));
     echo?.setAttribute('r',String(reach*ease(Math.max(0,(progress-.1)/.9))));
     const opacity=String(Math.min(1,progress*8)*Math.min(1,(1-progress)*5));
     sheen?.setAttribute('opacity',opacity);rim?.setAttribute('opacity',opacity);echo?.setAttribute('opacity',opacity);
     surface.dataset.progress=String(progress);
     if(progress<1)waveFrame=requestAnimationFrame(drawWave);
    };
    waveFrame=requestAnimationFrame(drawWave);
   }
   const mascot=source.querySelector<HTMLElement>('.contia-mascot');
   const papers=mascot?.querySelector<SVGElement>('.contia-organizing');
   if(papers)ledger=papers.animate([{opacity:1},{opacity:0}],{delay:duration-400,duration:400,easing:'ease-in-out',fill:'forwards'});
   if(to&&mascot)rotation=mascot.animate([
    {transform:getComputedStyle(mascot).transform==='none'?'rotate(0deg) skewY(0deg) scale(1,1)':getComputedStyle(mascot).transform,offset:0},
    {transform:'rotate(-5deg) skewY(-3deg) scale(1.12,.9)',offset:.18},
    {transform:'rotate(-5deg) skewY(-4deg) scale(.96,1.03)',offset:.38},
    {transform:'rotate(4deg) skewY(3deg) scale(.98,1.02)',offset:.58},
    {transform:'rotate(1deg) skewY(1deg) scale(1.04,.96)',offset:.78},
    {transform:'rotate(0deg) skewY(0deg) scale(1,1)',offset:1},
   ],{duration,easing:'cubic-bezier(.4,0,.2,1)',fill:'forwards'});
   animation=source.animate(to?[{transform:'translate(0,0) scale(1)',opacity:1},{transform:`translate(${to.left-from.left}px,${to.top-from.top}px) scale(${to.width/from.width},${to.height/from.height})`,opacity:1}]:[{opacity:1},{opacity:0}],{duration,easing:'cubic-bezier(.4,0,.2,1)',fill:'forwards'});
   animation.onfinish=()=>{updateDestination();waveFrame=requestAnimationFrame(finish);};
  }));
  return()=>{cancelled=true;cancelAnimationFrame(frame);cancelAnimationFrame(waveFrame);animation?.cancel();rotation?.cancel();ledger?.cancel();};
 },[leaving]);
 if(!visible)return null;
 return createPortal(<div ref={overlay} role="dialog" aria-modal="true" tabIndex={-1} className={`contia-welcome${greeting?' is-greeting':''}${leaving?' is-leaving':''}`} aria-label="Boas-vindas ao Conciliador" onKeyDown={event=>{if(event.key==='Escape'){event.preventDefault();if(ready)setLeaving(true);}}}>
  <svg ref={water} className="contia-water-transition" width="100%" height="100%" aria-hidden="true" focusable="false">
   <defs>
    <mask id={`${waterId}-reveal`} maskUnits="userSpaceOnUse" x="0" y="0" width="100%" height="100%">
     <rect width="100%" height="100%" fill="white"/>
     <circle className="contia-water-hole" cx="50%" cy="45%" r="0" fill="black"/>
    </mask>
    <radialGradient id={`${waterId}-sheen`}>
     <stop offset="72%" stopColor="#7dd3fc" stopOpacity="0"/>
     <stop offset="94%" stopColor="#9bd2bb" stopOpacity=".025"/>
     <stop offset="98%" stopColor="#7dd3fc" stopOpacity=".22"/>
     <stop offset="100%" stopColor="#9bd2bb" stopOpacity="0"/>
    </radialGradient>
    <linearGradient id={`${waterId}-rim`} x1="0" y1="0" x2="1" y2="1">
     <stop stopColor="#7dd3fc" stopOpacity=".35"/><stop offset=".5" stopColor="#9bd2bb" stopOpacity=".6"/><stop offset="1" stopColor="#7dd3fc" stopOpacity=".18"/>
    </linearGradient>
   </defs>
   <rect className="contia-water-surface" width="100%" height="100%" fill="#080c19" mask={`url(#${waterId}-reveal)`}/>
   <g className="contia-water-ripples">
    <circle className="contia-water-sheen" cx="50%" cy="45%" r="0" fill={`url(#${waterId}-sheen)`}/>
    <circle className="contia-water-rim" cx="50%" cy="45%" r="0" fill="none" stroke={`url(#${waterId}-rim)`}/>
    <circle className="contia-water-echo" cx="50%" cy="45%" r="0" fill="none" stroke="#9bd2bb"/>
   </g>
  </svg>
  <div className="contia-welcome-scene">
   <div ref={character} className="contia-welcome-character"><ContiaMascot state="idle" activity={greeting?'organizing':'idle'}/></div>
   <h1>Conciliador <span>Contábil</span></h1>
   <div className="contia-boot-progress" role="progressbar" aria-label="Carregando o Conciliador" aria-valuemin={0} aria-valuemax={100} aria-valuenow={complete?100:undefined} data-complete={complete}><span/></div>
  </div>
 </div>,document.body);
}
