import {useCallback,useLayoutEffect,useRef} from 'react';

export function useAutoResizeTextarea({value,minHeight=52,maxHeight=180}:{value:string;minHeight?:number;maxHeight?:number}){
 const textareaRef=useRef<HTMLTextAreaElement>(null);
 const adjustHeight=useCallback(()=>{
  const field=textareaRef.current;if(!field)return;
  field.style.height='auto';
  field.style.height=`${Math.max(minHeight,Math.min(field.scrollHeight,maxHeight))}px`;
 },[minHeight,maxHeight]);
 useLayoutEffect(()=>{adjustHeight();},[value,adjustHeight]);
 useLayoutEffect(()=>{window.addEventListener('resize',adjustHeight);return()=>window.removeEventListener('resize',adjustHeight);},[adjustHeight]);
 return {textareaRef,adjustHeight};
}
