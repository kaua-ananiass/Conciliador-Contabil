import {useEffect,useRef,useState} from 'react';
import {FormattedAnswer} from './FormattedAnswer';
import {useReducedMotion} from 'motion/react';
import {ThoughtChain,ThoughtChainStep,ThoughtChainTrigger,ThoughtChainContent,ThoughtChainItem} from './ui/components-ai-thought-chain';

export type RequestStage='context'|'response'|'validation'|'done';
const steps=[
 {id:'context',title:'Consultando o contexto',detail:'Empresa selecionada, plano de contas, regras e amostra recente de lançamentos.'},
 {id:'response',title:'Preparando a resposta',detail:'Análise dos anexos e consultas necessárias ao Fiscal, Contábil e dados locais desta empresa.'},
 {id:'validation',title:'Conferindo as propostas',detail:'Validação local de contas, valores e permissões antes de apresentar as propostas.'},
] as const;
export function RequestStages({stage}:{stage:RequestStage}){
 const current=stage==='done'?3:steps.findIndex(step=>step.id===stage);
 return <ThoughtChain>{steps.map((step,i)=><ThoughtChainStep key={step.id} defaultOpen status={i<current?'done':i===current?'active':'pending'}><ThoughtChainTrigger>{step.title}</ThoughtChainTrigger><ThoughtChainContent><ThoughtChainItem>{step.detail}</ThoughtChainItem></ThoughtChainContent></ThoughtChainStep>)}</ThoughtChain>;
}
/** A presentation reveal of the validated answer, never the model's private reasoning. */
export function AnimatedAnswer({text,animate}:{text:string;animate:boolean}){
 const reduced=useReducedMotion(),[progress,setProgress]=useState(animate&&!reduced?0:1),started=useRef(false);
 useEffect(()=>{
  if(!animate||reduced){setProgress(1);return;}
  if(started.current)return;started.current=true;
  let frame=0,start=0;const duration=Math.min(2400,Math.max(400,text.length*4));
  const tick=(now:number)=>{if(!start)start=now;const fraction=Math.min(1,(now-start)/duration);setProgress(fraction);if(fraction<1)frame=requestAnimationFrame(tick);};
  frame=requestAnimationFrame(tick);return()=>{cancelAnimationFrame(frame);started.current=false;};
 },[text,animate,reduced]);
 return <div className={`guia-message-content imposto-answer contia-formatted-answer ${progress<1?'revealing':''}`}><FormattedAnswer text={text} progress={progress}/></div>;
}
