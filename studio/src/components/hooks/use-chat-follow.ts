import {useCallback,useEffect,useRef} from 'react';

/** Follow growing answers inside the transcript, without moving the application page. */
export function useChatFollow(active:boolean){
 const scrollRef=useRef<HTMLDivElement>(null),contentRef=useRef<HTMLDivElement>(null);
 const following=useRef(true),frame=useRef(0);
 const schedule=useCallback(()=>{
  cancelAnimationFrame(frame.current);
  frame.current=requestAnimationFrame(()=>{const viewport=scrollRef.current;if(viewport&&following.current)viewport.scrollTop=viewport.scrollHeight;});
 },[]);
 const followLatest=useCallback(()=>{following.current=true;schedule();},[schedule]);
 useEffect(()=>{
  const viewport=scrollRef.current,content=contentRef.current;
  if(!active||!viewport||!content)return;
  following.current=true;let previous=viewport.scrollTop;
  const onScroll=()=>{
   const distance=viewport.scrollHeight-viewport.clientHeight-viewport.scrollTop;
   if(distance<48)following.current=true;
   else if(viewport.scrollTop<previous-1)following.current=false;
   previous=viewport.scrollTop;
  };
  const onWheel=(event:WheelEvent)=>{if(event.deltaY<0)following.current=false;};
  const observer=new ResizeObserver(schedule);observer.observe(content);
  viewport.addEventListener('scroll',onScroll,{passive:true});viewport.addEventListener('wheel',onWheel,{passive:true});schedule();
  return()=>{observer.disconnect();cancelAnimationFrame(frame.current);viewport.removeEventListener('scroll',onScroll);viewport.removeEventListener('wheel',onWheel);};
 },[active,schedule]);
 return {scrollRef,contentRef,followLatest};
}
