#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{io::Write, path::PathBuf, process::{Command,Stdio}};
use serde_json::Value;
use tauri::{Emitter,Manager};
mod chatgpt;
mod guia_tools;
mod secure_store;
fn project_root() -> Result<PathBuf,String> {
    if let Some(path)=std::env::var_os("ADEN_PROJECT_ROOT") {return Ok(PathBuf::from(path));}
    let exe=std::env::current_exe().map_err(|_|"Não foi possível localizar o aplicativo.")?;
    for base in exe.ancestors() {if base.join("aden/desktop_api.py").exists() || base.join("backend/AdenBackend.exe").exists(){return Ok(base.to_path_buf());}}
    let dev=PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
    if dev.join("aden/desktop_api.py").exists(){return Ok(dev);}
    Err("Os serviços do Conciliador Contábil não foram encontrados. Abra pelo iniciador do programa.".into())
}
fn backend_request(request:Value)->Result<Value,String>{
        let root=project_root()?;
        let python=root.join(".venv/Scripts/python.exe");
        let local_backend=root.join("backend/AdenBackend.exe");
        let newest=root.join("dist/backend-0.3.12/AdenBackend/AdenBackend.exe");
        let previous=root.join("dist/backend-0.3.11/AdenBackend/AdenBackend.exe");
        let current_backend=if newest.exists(){newest}else if previous.exists(){previous}else{root.join("dist/backend-0.3.9/AdenBackend/AdenBackend.exe")};
        let backend=if local_backend.exists(){local_backend}else if current_backend.exists(){current_backend}else{root.join("dist/backend-0.3.0/AdenBackend/AdenBackend.exe")};
        let mut command=if backend.exists() && !cfg!(debug_assertions) {Command::new(backend)}else{let mut c=Command::new(python);c.args(["-m","aden.desktop_api"]);c};
        command.current_dir(&root).arg("--data-dir").arg(std::env::var_os("ADEN_DATA_DIR").map(PathBuf::from).unwrap_or_else(|| if root.join("aden/desktop_api.py").exists(){root.join("dados")}else{std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or(root.clone()).join("AdenMapeador")}))
            .env("PYTHONUTF8","1").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
        #[cfg(windows)] {use std::os::windows::process::CommandExt;command.creation_flags(0x08000000);}
        let mut child=command.spawn().map_err(|_|"Não foi possível iniciar os serviços do Conciliador Contábil.".to_string())?;
        child.stdin.take().ok_or("Entrada indisponível.")?.write_all(serde_json::to_string(&request).map_err(|_|"Solicitação inválida.")?.as_bytes()).map_err(|_|"Falha ao enviar solicitação.")?;
        let output=child.wait_with_output().map_err(|_|"O serviço não respondeu.")?;
        let reply:Value=serde_json::from_slice(&output.stdout).map_err(|_|"O serviço retornou uma resposta inválida. Confira a instalação do backend.".to_string())?;
        if reply["ok"]==true {Ok(reply["data"].clone())}else{Err(reply["error"].as_str().unwrap_or("Não foi possível concluir.").to_string())}
}
#[tauri::command]
async fn aden_request(request:Value)->Result<Value,String>{
    tauri::async_runtime::spawn_blocking(move||backend_request(request)).await.map_err(|_|"O serviço foi interrompido.".to_string())?
}
#[tauri::command]
async fn guia_chatgpt(app:tauri::AppHandle,mut request:Value)->Result<Value,String>{
    if request["action"]=="cancel"{chatgpt::cancel();return Ok(serde_json::json!({"cancelled":true}));}
    if !matches!(request["action"].as_str(),Some("status"|"login"|"logout"|"models"|"usage"|"select_account"|"chat")){
        return Err("Ação da Contia indisponível.".into());
    }
    let dir=app.path().app_data_dir().map_err(|_|"Pasta local da Contia indisponível.".to_string())?.join("guia").join("chatgpt");
    tauri::async_runtime::spawn_blocking(move||{
        let chat=request["action"]=="chat";
        let rules_only=request["rules_only"]==true;
        let connections=request.as_object_mut().and_then(|o|o.remove("connections")).unwrap_or(Value::Null);
        let decision=request.as_object_mut().and_then(|o|o.remove("rule_decision")).unwrap_or(Value::Null);
        let mut rule_choices=Vec::<Value>::new();
        let mut consultations=Vec::<Value>::new();
        let scope=serde_json::json!({"company":request["company"],"plan":request["plan"]});
        let id=request["request_id"].as_str().unwrap_or("").chars().take(100).collect::<String>();
        let progress=|stage:&str|{if chat{let _=app.emit("guia-progress",serde_json::json!({"request_id":id,"stage":stage}));}};
        if chat{
            progress("context");
            request["context"]=backend_request(serde_json::json!({"action":"guia_context","payload":scope}))?;
            request["context"]["user_rule_decision"]=decision.clone();
        }
        progress("response");
        request["allow_queries"]=serde_json::json!(chat);
        let result=chatgpt::action_with_tools(&dir,request,|delta|{if chat{let _=app.emit("guia-text-delta",serde_json::json!({"request_id":id,"delta":delta}));}},|name,arguments|{
            let _=app.emit("guia-query",serde_json::json!({"request_id":id,"tool":name}));
            let mut payload=scope.clone();payload["tool"]=serde_json::json!(name);payload["arguments"]=arguments;payload["connections"]=connections.clone();
            let result=backend_request(serde_json::json!({"action":"guia_query","payload":payload}));
            consultations.push(serde_json::json!({"tool":name,"success":result.is_ok()}));
            let result=result?;
            if name=="consultar_regras"{if let Some(rules)=result["rules"].as_array(){rule_choices.extend(rules.iter().cloned());}}
            Ok(result)
        })?;
        if chat{
            progress("validation");
            let mut payload=scope;payload["rules_only"]=serde_json::json!(rules_only);payload["response"]=result["message"].clone();
            payload["rule_choices"]=serde_json::json!(rule_choices);payload["rule_decision"]=decision;
            let mut prepared=backend_request(serde_json::json!({"action":"guia_prepare","payload":payload}))?;
            prepared["consultations"]=serde_json::json!(consultations);
            return Ok(prepared);
        }
        Ok(result)
    }).await.map_err(|_|"A operação da Contia foi interrompida.".to_string())?
}
#[tauri::command]
fn aden_legacy()->Result<(),String>{
    let root=project_root()?;
    let exe=root.join("dist/0.2.36/AdenMapeador/AdenMapeador.exe");
    if !exe.exists(){return Err("O editor anterior não está incluído nesta distribuição.".into());}
    Command::new(exe).arg("--data-dir").arg(std::env::var_os("ADEN_DATA_DIR").map(PathBuf::from).unwrap_or(root.join("dados"))).spawn().map_err(|_|"Não foi possível abrir o editor anterior.".to_string())?;
    Ok(())
}
#[tauri::command]
fn open_update_download()->Result<(),String>{
    let url="https://github.com/kaua-ananiass/Conciliador-Contabil/releases/latest";
    let mut command=Command::new("explorer.exe");command.arg(url);
    #[cfg(windows)] {use std::os::windows::process::CommandExt;command.creation_flags(0x08000000);}
    command.spawn().map_err(|e|format!("Nao foi possivel abrir o navegador: {e}"))?;
    Ok(())
}
fn main(){tauri::Builder::default().plugin(tauri_plugin_dialog::init()).plugin(tauri_plugin_updater::Builder::new().build()).invoke_handler(tauri::generate_handler![aden_request,aden_legacy,guia_chatgpt,open_update_download]).run(tauri::generate_context!()).expect("Falha ao abrir Conciliador Contábil");}
