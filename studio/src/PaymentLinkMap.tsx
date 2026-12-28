import {useEffect,useRef,useState} from 'react';
import {api} from './api';
import {Plus,Minus,Maximize,ArrowUpRight,Loader2} from 'lucide-react';
import './payment-link-map.css';
type Row={id:number;supplier_name:string;document:string;amount_cents:number};
type Node={id:string;x:number;y:number;kind:string;title:string;supplier?:string;document?:string;date?:string;bank?:string;amount?:number;entry?:number;company?:number;plan?:number;workbook?:number;lines?:{side:string;code:string;name:string;amount:number}[]};
type Graph={nodes:Node[];edges:{source:string;target:string;state:string;label?:string}[];warnings:string[];linked:boolean};
const money=(value:number)=>new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(value/100);
export default function PaymentLinkMap({company,plan,rows,onOpen}:{company:number;plan:number;rows:Row[];onOpen:(node:Node)=>void}){
 const [selected,setSelected]=useState(rows[0]?.id||0),[graph,setGraph]=useState<Graph|null>(null),[error,setError]=useState(''),[loading,setLoading]=useState(false);
 const [view,setView]=useState({x:30,y:25,scale:1});const drag=useRef<{x:number;y:number;vx:number;vy:number}|null>(null);
 const viewport=useRef<HTMLDivElement>(null);
 useEffect(()=>{const el=viewport.current;if(!el)return;const wheel=(e:WheelEvent)=>{e.preventDefault();const box=el.getBoundingClientRect(),px=e.clientX-box.left,py=e.clientY-box.top;setView(v=>{const scale=Math.max(.25,Math.min(2,v.scale*(e.deltaY<0?1.08:.92)));return {scale,x:px-(px-v.x)*scale/v.scale,y:py-(py-v.y)*scale/v.scale};});};el.addEventListener('wheel',wheel,{passive:false});return()=>el.removeEventListener('wheel',wheel);},[]);
 useEffect(()=>{if(!rows.some(r=>r.id===selected))setSelected(rows[0]?.id||0);},[rows,selected]);
 function fit(value:Graph){const box=viewport.current?.getBoundingClientRect();if(!box)return;const width=Math.max(...value.nodes.map(n=>n.x+320))+40,height=Math.max(...value.nodes.map(n=>n.y+145))+40;const scale=Math.min(1,(box.width-32)/width,(box.height-32)/height);setView({x:(box.width-width*scale)/2,y:16,scale});}
 useEffect(()=>{let active=true;setGraph(null);setError('');if(!selected)return;setLoading(true);void api('payment_graph',{company,plan,id:selected}).then(value=>{if(active){setGraph(value);fit(value);}}).catch(e=>{if(active)setError(String(e));}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[company,plan,selected]);
 const zoom=(factor:number)=>setView(v=>({...v,scale:Math.max(.25,Math.min(2,v.scale*factor))}));
 return <section className="payment-link-map" aria-label="Mapa de vínculos entre empresas">
  <header><label>Pagamento<select value={selected} onChange={e=>setSelected(Number(e.target.value))}>{rows.map(row=><option key={row.id} value={row.id}>{row.supplier_name} · {row.document||'Sem documento'} · {money(row.amount_cents)}</option>)}</select></label><div><button className="icon" aria-label="Diminuir zoom" onClick={()=>zoom(.85)}><Minus size={16}/></button><span>{Math.round(view.scale*100)}%</span><button className="icon" aria-label="Aumentar zoom" onClick={()=>zoom(1.15)}><Plus size={16}/></button><button className="icon" aria-label="Centralizar mapa" onClick={()=>graph&&fit(graph)}><Maximize size={16}/></button></div></header>
  <div className="payment-map-legend"><span>● Vínculo registrado</span><span>● Conferir</span><span>● Ausente</span><small>Arraste o fundo para navegar · role para ampliar</small></div>
  {graph&&!graph.linked&&<p className="payment-map-info">Este pagamento não possui contrapartida vinculada em outra empresa.</p>}{error&&<p role="alert">{error}</p>}{graph?.warnings.map(w=><p className="payment-map-warning" key={w}>{w}</p>)}
  <div ref={viewport} className="payment-map-viewport" onPointerDown={e=>{if((e.target as HTMLElement).closest('button,article'))return;drag.current={x:e.clientX,y:e.clientY,vx:view.x,vy:view.y};e.currentTarget.setPointerCapture(e.pointerId);}} onPointerMove={e=>{const d=drag.current;if(d)setView(v=>({...v,x:d.vx+e.clientX-d.x,y:d.vy+e.clientY-d.y}));}} onPointerUp={()=>drag.current=null} onPointerCancel={()=>drag.current=null}>
   {loading&&<div className="payment-map-empty"><Loader2 className="spin"/>Carregando vínculos…</div>}
   {!loading&&!selected&&<div className="payment-map-empty">Nenhum pagamento nos filtros selecionados.</div>}
   {graph&&<div className="payment-map-world" style={{transform:`translate(${view.x}px,${view.y}px) scale(${view.scale})`}}>
    <svg className="payment-map-lines" width="1600" height={Math.max(...graph.nodes.map(n=>n.y))+400} aria-hidden="true">{graph.edges.map((edge,i)=>{const a=graph.nodes.find(n=>n.id===edge.source)!,b=graph.nodes.find(n=>n.id===edge.target)!;const vertical=a.x===b.x;const path=vertical?`M ${a.x+160} ${a.y+145} L ${a.x+160} ${b.y}`:`M ${a.x+320} ${a.y+72} C ${a.x+345} ${a.y+72}, ${b.x-25} ${b.y+72}, ${b.x} ${b.y+72}`;return <g key={i} className={'map-link-'+edge.state}><path d={path}/>{edge.label&&<text x={a.x+175} y={(a.y+145+b.y)/2}>{edge.label}</text>}</g>;})}</svg>
    {graph.nodes.map(node=><article key={node.id} className={'payment-map-node map-node-'+node.kind} style={{left:node.x,top:node.y}}><small>{node.kind==='payment'?'PAGAMENTO · '+node.date:node.title}</small>{node.kind==='payment'?<><strong>{node.title}</strong><span title={node.supplier}>{node.supplier}</span><div><b>{money(node.amount||0)}</b><span>NF {node.document||'—'}</span></div><footer><span title={node.bank}>{node.bank||'Conta não informada'}</span><button className="icon" title="Abrir pagamento original" aria-label={'Abrir pagamento '+node.entry} onClick={()=>onOpen(node)}><ArrowUpRight size={16}/></button></footer></>:node.lines?<div className="payment-map-parts">{node.lines.map((line,i)=><div key={i}><span>{line.side} <b>{line.code}</b></span><span title={line.name}>{line.name}</span><b>{money(line.amount)}</b></div>)}</div>:<strong>{node.supplier}</strong>}</article>)}
   </div>}
  </div>
 </section>;
}
