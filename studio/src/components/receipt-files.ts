export type ReceiptMeta={id:string;name:string;mime:string;size:number};
export type Receipt=ReceiptMeta&{dataUrl:string;scope:string;chat:string};
export const MAX_FILES=5,MAX_FILE_BYTES=5*1024*1024,MAX_TOTAL_BYTES=15*1024*1024;
function database():Promise<IDBDatabase>{return new Promise((resolve,reject)=>{const request=indexedDB.open('aden-imposto-files',1);request.onupgradeneeded=()=>{const store=request.result.createObjectStore('files',{keyPath:'id'});store.createIndex('chat','chat');};request.onerror=()=>reject(Error('Não foi possível abrir os anexos locais.'));request.onsuccess=()=>resolve(request.result);});}
async function operate<T>(mode:IDBTransactionMode,run:(store:IDBObjectStore)=>IDBRequest<T>):Promise<T>{
 const db=await database();try{return await new Promise((resolve,reject)=>{const tx=db.transaction('files',mode);const request=run(tx.objectStore('files'));let result:T;request.onsuccess=()=>{result=request.result;};tx.oncomplete=()=>resolve(result);tx.onerror=()=>reject(Error('Não foi possível salvar ou ler o anexo. Confira o espaço disponível.'));tx.onabort=()=>reject(Error('A operação do anexo foi interrompida.'));});}finally{db.close();}
}
export const saveReceipt=(file:Receipt)=>operate('readwrite',store=>store.put(file));
export async function readReceipt(meta:ReceiptMeta,scope:string,chat:string):Promise<Receipt>{const found=await operate<Receipt|undefined>('readonly',store=>store.get(meta.id));if(!found||found.scope!==scope||found.chat!==chat)throw Error(`O arquivo ${meta.name} não está disponível neste computador. Anexe novamente.`);return found;}
export async function removeReceipt(id:string){await operate('readwrite',store=>store.delete(id));}
export async function removeChatReceipts(chat:string,scope:string){
 const db=await database();try{await new Promise<void>((resolve,reject)=>{const tx=db.transaction('files','readwrite');const cursor=tx.objectStore('files').index('chat').openCursor(IDBKeyRange.only(chat));cursor.onsuccess=()=>{const item=cursor.result;if(item){if(item.value.scope===scope)item.delete();item.continue();}};tx.oncomplete=()=>resolve();tx.onerror=()=>reject(Error('Não foi possível remover os arquivos locais da conversa.'));});}finally{db.close();}
}
export async function readUpload(file:File,scope:string,chat:string):Promise<Receipt>{
 if(!file.size||file.size>MAX_FILE_BYTES)throw Error(`${file.name}: use um arquivo de até 5 MB, que não esteja vazio.`);
 if(file.name.length>160||/[\\/\x00-\x1f]/.test(file.name))throw Error('O nome do arquivo é inválido ou muito longo.');
 const name=file.name.toLowerCase(),bytes=new Uint8Array(await file.arrayBuffer());let mime='';
 if(name.endsWith('.pdf')&&new TextDecoder().decode(bytes.slice(0,5))==='%PDF-')mime='application/pdf';
 if(name.endsWith('.png')&&[137,80,78,71,13,10,26,10].every((byte,i)=>bytes[i]===byte))mime='image/png';
 if(/\.jpe?g$/.test(name)&&bytes[0]===255&&bytes[1]===216&&bytes[2]===255)mime='image/jpeg';
 if(!mime)throw Error(`${file.name}: envie um PDF, PNG ou JPG no formato original.`);
 const dataUrl=await new Promise<string>((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result));reader.onerror=()=>reject(Error(`Não foi possível ler ${file.name}.`));reader.readAsDataURL(new Blob([bytes],{type:mime}));});
 return {id:crypto.randomUUID(),name:file.name,mime,size:file.size,dataUrl,scope,chat};
}
