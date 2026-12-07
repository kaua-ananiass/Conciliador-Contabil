"""Credenciais locais protegidas pelo DPAPI do usuário Windows atual."""
import json
import os
from pathlib import Path
import tempfile


def arquivo():
    base=os.environ.get('LOCALAPPDATA')
    if not base:raise RuntimeError('LOCALAPPDATA indisponível. Inicie com o seu usuário do Windows.')
    return Path(base)/'ConciliadorMCP'/'conexao.dpapi'


def carregar():
    path=arquivo()
    if not path.exists():return None
    try:
        import win32crypt
        _,raw=win32crypt.CryptUnprotectData(path.read_bytes(),None,None,None,1)
        data=json.loads(raw.decode('utf-8'))
        required=('host','port','dbname','user','password','tunnel','api_key')
        if not isinstance(data,dict) or not all(isinstance(data.get(k),str) and data[k] for k in required):
            raise ValueError('Formato inválido')
        return data
    except Exception:
        raise RuntimeError('Não foi possível abrir a configuração protegida. Use o mesmo usuário Windows ou execute o iniciador com --configurar.') from None


def salvar(data):
    import win32crypt
    raw=json.dumps(data,ensure_ascii=False).encode('utf-8')
    protected=win32crypt.CryptProtectData(raw,'Conciliador MCP',None,None,None,1)
    path=arquivo();path.parent.mkdir(parents=True,exist_ok=True)
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,suffix='.tmp',delete=False) as output:
            temporary=Path(output.name);output.write(protected)
        temporary.replace(path)
    finally:
        if temporary is not None and temporary.exists():temporary.unlink()
    return path
