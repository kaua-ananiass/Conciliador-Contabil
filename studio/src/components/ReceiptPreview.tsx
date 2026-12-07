import {useEffect,useState} from 'react';
import {readReceipt,type ReceiptMeta} from './receipt-files';
export function ReceiptPreview({file,scope,chat}:{file:ReceiptMeta;scope:string;chat:string}){
 const [url,setUrl]=useState('');
 useEffect(()=>{let active=true;void readReceipt(file,scope,chat).then(receipt=>{if(active)setUrl(receipt.dataUrl);}).catch(()=>{});return()=>{active=false;};},[file.id,scope,chat]);
 return url?<figure className="imposto-image-context"><img src={url} alt={`Imagem enviada: ${file.name}`}/><figcaption>{file.name}</figcaption></figure>:null;
}
