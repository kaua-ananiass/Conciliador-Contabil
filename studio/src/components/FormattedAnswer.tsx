import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import './formatted-answer.css';

type Node={type:string;value?:string;children?:Node[]};
/** Highlights only literal amounts, dates and document references already in the answer. */
function emphasizeFacts(){
 return (tree:Node)=>{
  function walk(node:Node){
   if(!node.children||['strong','emphasis','link','code','inlineCode'].includes(node.type))return;
   node.children=node.children.flatMap(child=>{
    if(child.type!=='text'){walk(child);return [child];}
    const text=child.value||'',pattern=/R\$\s*\d+(?:\.\d{3})*(?:,\d{2})?|\b\d{2}\/\d{2}\/\d{4}\b|\bNF(?:-e|S-e)?\s*#?\s*\d+(?:[./-]\d+)*/gi;
    const parts:Node[]=[];let offset=0;
    for(const match of text.matchAll(pattern)){
     const index=match.index!;if(index>offset)parts.push({type:'text',value:text.slice(offset,index)});
     parts.push({type:'strong',children:[{type:'text',value:match[0]}]});offset=index+match[0].length;
    }
    if(!parts.length)return [child];if(offset<text.length)parts.push({type:'text',value:text.slice(offset)});return parts;
   });
  }
  walk(tree);
 };
}
/** Reveal parsed content, keeping Markdown delimiters and structure out of the animation. */
function revealContent({progress}:{progress:number}){
 return (tree:Node)=>{
  if(progress>=1)return;
  const length=(node:Node):number=>['text','code','inlineCode'].includes(node.type)?(node.value||'').length:(node.children||[]).reduce((sum,child)=>sum+length(child),0);
  let remaining=Math.ceil(length(tree)*progress);
  function trim(node:Node):Node|undefined{
   if(remaining<=0)return undefined;
   if(node.type==='table'){remaining-=length(node);return node;}
   if(['text','code','inlineCode'].includes(node.type)){const value=(node.value||'').slice(0,remaining);remaining-=value.length;return {...node,value};}
   if(node.children){const children=node.children.map(trim).filter((child):child is Node=>!!child);return children.length?{...node,children}:undefined;}
   return node;
  }
  tree.children=(tree.children||[]).map(trim).filter((child):child is Node=>!!child);
 };
}
export function FormattedAnswer({text,progress=1}:{text:string;progress?:number}){
 return <div className="contia-rich-text" aria-busy={progress<1}>
  <Markdown remarkPlugins={[remarkGfm,emphasizeFacts,[revealContent,{progress}]]} skipHtml
   allowedElements={['p','strong','em','del','h1','h2','h3','h4','h5','h6','ul','ol','li','blockquote','code','pre','table','thead','tbody','tr','th','td','a','hr','br','input']}
   urlTransform={url=>/^https?:\/\//i.test(url)?url:''}
   components={{
    h1:({children})=><h2>{children}</h2>,
    h4:({children})=><h3>{children}</h3>,h5:({children})=><h3>{children}</h3>,h6:({children})=><h3>{children}</h3>,
    table:({children})=><div className="contia-answer-table" role="region" aria-label="Tabela de informações" tabIndex={0}><table>{children}</table></div>,
    a:({href,children})=>href?<a href={href} target="_blank" rel="noopener noreferrer">{children}</a>:<span>{children}</span>,
   }}>{text}</Markdown>
 </div>;
}
