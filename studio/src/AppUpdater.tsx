import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { isTauri } from '@tauri-apps/api/core';
import { getVersion } from '@tauri-apps/api/app';
import { check, type Update } from '@tauri-apps/plugin-updater';
import { confirm } from '@tauri-apps/plugin-dialog';
import { Download, RefreshCw, X } from 'lucide-react';
import './AppUpdater.css';

export function AppUpdater({ settings, blocked }: { settings: boolean; blocked: boolean }) {
  const [version,setVersion]=useState('');
  const [update,setUpdate]=useState<Update|null>(null);
  const [status,setStatus]=useState('');
  const [checking,setChecking]=useState(false);
  const [installing,setInstalling]=useState(false);
  const [percent,setPercent]=useState<number|null>(null);
  const [hidden,setHidden]=useState(false);
  const [settingsTarget,setSettingsTarget]=useState<HTMLElement|null>(null);
  useEffect(()=>setSettingsTarget(settings?document.getElementById('app-update-settings'):null),[settings]);
  const lock=useRef(false);
  const pending=useRef<Update|null>(null);
  async function verify(manual=false) {
    if(lock.current)return;
    if(!isTauri()||import.meta.env.DEV){if(manual)setStatus('A verificação está disponível no programa instalado.');return;}
    lock.current=true;setChecking(true);
    if(manual)setStatus('Verificando atualizações…');
    try {
      const available=await check({timeout:20000});
      await pending.current?.close();pending.current=available;setUpdate(available);
      if(available){setHidden(false);setStatus('');}
      else if(manual)setStatus('Você está usando a versão mais recente.');
    } catch { if(manual)setStatus('Não foi possível verificar agora. Confira a conexão e tente novamente.'); }
    finally{lock.current=false;setChecking(false);}
  }
  useEffect(()=>{
    if(isTauri())void getVersion().then(setVersion).catch(()=>{});
    const timer=window.setTimeout(()=>void verify(),10000);
    const repeat=window.setInterval(()=>void verify(),6*60*60*1000);
    return()=>{window.clearTimeout(timer);window.clearInterval(repeat);void pending.current?.close();};
  },[]);
  async function install(){
    if(!update||blocked||lock.current)return;
    if(!await confirm('Salve seu trabalho antes de continuar. O Conciliador será fechado para instalar a atualização. Deseja baixar e instalar?',{title:'Atualizar Conciliador',kind:'warning'}))return;
    lock.current=true;setInstalling(true);setStatus('Baixando atualização…');setPercent(null);
    let downloaded=0,total=0;
    try{
      await update.downloadAndInstall(event=>{
        if(event.event==='Started'){total=event.data.contentLength||0;downloaded=0;}
        if(event.event==='Progress'){downloaded+=event.data.chunkLength;if(total)setPercent(Math.min(100,Math.round(downloaded/total*100)));}
        if(event.event==='Finished'){setPercent(100);setStatus('Download verificado. Iniciando instalação…');}
      });
    }catch{setStatus('Não foi possível instalar a atualização. Tente novamente.');}
    finally{lock.current=false;setInstalling(false);}
  }
  return <>
    {settingsTarget&&createPortal(<section className="settings-block"><h2>Atualizações</h2><p>Conciliador Contábil {version&&`· versão ${version}`}</p><button className="secondary" disabled={checking||installing} onClick={()=>void verify(true)}><RefreshCw size={16}/> {checking?'Verificando…':'Verificar atualizações'}</button>{status&&!update&&<p role="status">{status}</p>}</section>,settingsTarget)}
    {update&&!hidden&&<aside className="app-update" aria-label="Atualização disponível" aria-live="polite">
      {!installing&&<button className="icon update-close" aria-label="Lembrar depois" onClick={()=>setHidden(true)}><X size={16}/></button>}
      <span className="update-label">NOVA VERSÃO DISPONÍVEL</span><h3>Conciliador {update.version}</h3>
      {update.body&&<p className="update-notes">{update.body}</p>}
      {status&&<p role="status">{status}</p>}
      {installing&&<progress aria-label="Download da atualização" max={100} value={percent??undefined}/>}
      {blocked&&<small>Conclua o lançamento ou a operação em andamento para instalar.</small>}
      <button className="primary" disabled={blocked||installing||checking} onClick={()=>void install()}><Download size={16}/>{installing?`Instalando${percent===null?'…':` · ${percent}%`}`:'Baixar e instalar'}</button>
    </aside>}
  </>;
}
