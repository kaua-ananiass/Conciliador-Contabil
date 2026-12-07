"""Credencial OAuth protegida pelo usuário atual do Windows (DPAPI)."""
import base64,ctypes,hashlib,json,os,re
from pathlib import Path
from urllib.parse import urlsplit

class Blob(ctypes.Structure):
    _fields_=[('size',ctypes.c_ulong),('data',ctypes.POINTER(ctypes.c_ubyte))]

def crypt(data,decrypt=False):
    if os.name!='nt':raise ValueError('A proteção de credenciais requer o Windows.')
    buffer=ctypes.create_string_buffer(data);source=Blob(len(data),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte)));target=Blob()
    function=ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
    function.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_ulong,ctypes.POINTER(Blob)]
    function.restype=ctypes.c_int
    if not function(ctypes.byref(source),None,None,None,None,1,ctypes.byref(target)):
        raise ValueError('Não foi possível acessar a credencial protegida deste usuário Windows.')
    try:return ctypes.string_at(target.data,target.size)
    finally:
        ctypes.windll.kernel32.LocalFree.argtypes=[ctypes.c_void_p]
        ctypes.windll.kernel32.LocalFree(ctypes.cast(target.data,ctypes.c_void_p))

def validate(config):
    result={k:str(config.get(k,'')).strip() for k in ('base_url','tenant_id','client_id','scope')}
    url=urlsplit(result['base_url'])
    if url.scheme!='https' or url.hostname!='app.lumentax.com.br' or url.username or url.password or url.query or url.fragment:
        raise ValueError('Informe a URL HTTPS oficial da API Lumen Tax, sem credenciais ou parâmetros.')
    result['base_url']=result['base_url'].rstrip('/')
    for field in ('tenant_id','client_id'):
        if not re.fullmatch(r'[0-9a-fA-F-]{36}',result[field]):raise ValueError('Confira o Tenant ID e o Client ID do OAuth.')
    if not result['scope'] or '\n' in result['scope']:raise ValueError('Informe o escopo OAuth.')
    result['page_size']=int(config.get('page_size',25))
    if not 1<=result['page_size']<=100:raise ValueError('Use entre 1 e 100 clientes por página.')
    return result

def source_key(config):
    return hashlib.sha256(json.dumps([config[k] for k in ('base_url','tenant_id','client_id','scope')]).encode()).hexdigest()

def path(directory):return Path(directory)/'lumen_conexao.json'

def load(directory,secret=False):
    file=path(directory)
    if not file.exists():return None
    stored=json.loads(file.read_text(encoding='utf-8'));config=validate(stored)
    config['source_key']=source_key(config)
    if secret:config['client_secret']=crypt(base64.b64decode(stored['protected_secret']),True).decode('utf-8')
    return config

def save(directory,values):
    config=validate(values);secret=str(values.get('client_secret') or '')
    old=load(directory,True) if not secret and path(directory).exists() else None
    if not secret:secret=old['client_secret'] if old else ''
    if not secret or secret=='__COPIAR_DO_CLIPBOARD__':raise ValueError('Informe o segredo OAuth da Lumen.')
    stored={**config,'protected_secret':base64.b64encode(crypt(secret.encode())).decode()}
    temporary=path(directory).with_suffix('.tmp')
    temporary.write_text(json.dumps(stored,ensure_ascii=False),encoding='utf-8');temporary.replace(path(directory))
    return load(directory)

def import_env(directory,filename):
    file=Path(filename)
    if file.suffix.lower()!='.env' and file.name!='.env':raise ValueError('Selecione o arquivo .env da integração Lumen.')
    config={}
    for line in file.read_text(encoding='utf-8-sig').splitlines():
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            key,value=line.split('=',1);config[key.strip()]=value.strip().strip('"').strip("'")
    fields={'API_BASE_URL':'base_url','AZURE_TENANT_ID':'tenant_id','OAUTH_CLIENT_ID':'client_id','OAUTH_CLIENT_SECRET':'client_secret','OAUTH_SCOPE':'scope','PAGE_SIZE':'page_size'}
    return save(directory,{target:config.get(source,'') for source,target in fields.items()})
