use std::{fs,path::Path};
#[cfg(windows)]
#[repr(C)]
struct WindowsDataBlob { size:u32, data:*mut u8 }
#[cfg(windows)]
#[link(name="crypt32")]
extern "system" {
    fn CryptProtectData(input:*const WindowsDataBlob,description:*const u16,entropy:*const WindowsDataBlob,reserved:*const std::ffi::c_void,prompt:*const std::ffi::c_void,flags:u32,output:*mut WindowsDataBlob)->i32;
    fn CryptUnprotectData(input:*const WindowsDataBlob,description:*mut *mut u16,entropy:*const WindowsDataBlob,reserved:*const std::ffi::c_void,prompt:*const std::ffi::c_void,flags:u32,output:*mut WindowsDataBlob)->i32;
}
#[cfg(windows)]
#[link(name="kernel32")]
extern "system" {
    fn LocalFree(mem:*mut std::ffi::c_void)->*mut std::ffi::c_void;
}
#[cfg(windows)]
fn dpapi(data:&[u8],protect:bool)->Result<Vec<u8>,String>{
    let input=WindowsDataBlob{size:data.len().try_into().map_err(|_|"Dados grandes demais".to_string())?,data:data.as_ptr() as *mut u8};
    let mut output=WindowsDataBlob{size:0,data:std::ptr::null_mut()};
    let ok=unsafe {
        if protect {
            CryptProtectData(&input,std::ptr::null(),std::ptr::null(),std::ptr::null(),std::ptr::null(),1,&mut output)
        } else {
            CryptUnprotectData(&input,std::ptr::null_mut(),std::ptr::null(),std::ptr::null(),std::ptr::null(),1,&mut output)
        }
    };
    if ok==0{return Err(format!("Protecao de credenciais do Windows indisponivel: {}",std::io::Error::last_os_error()));}
    let decrypted=if output.data.is_null(){Vec::new()}else{unsafe{std::slice::from_raw_parts(output.data,output.size as usize).to_vec()}};
    unsafe { LocalFree(output.data as *mut std::ffi::c_void); }
    Ok(decrypted)
}
pub(crate) fn secure_write(path:&Path,payload:&[u8])->Result<(),String>{
    #[cfg(windows)]
    let payload={
        let mut data=b"GCP1".to_vec();data.extend_from_slice(&dpapi(&payload,true)?);data
    };
    #[cfg(not(windows))] return Err("Armazenamento protegido requer Windows.".into());
    fs::write(path,payload).map_err(|e|e.to_string())
}
pub(crate) fn secure_read(path:&Path)->Result<Vec<u8>,String>{
    let bytes=fs::read(path).map_err(|e|e.to_string())?;
    #[cfg(windows)]
    {
        if !bytes.starts_with(b"GCP1"){return Err("Formato de credenciais inválido; conecte novamente".into());}
        return dpapi(&bytes[4..],false);
    }
    #[cfg(not(windows))]
    { Err("Armazenamento protegido requer Windows.".into()) }
}

