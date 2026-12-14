"""Opt-in database credentials protected by the current Windows user's DPAPI."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

from .lumen_credentials import crypt

KINDS = ('contabil', 'fiscal')
FIELDS = ('host', 'port', 'dbname', 'user', 'sslmode')


def location(directory, kind):
    if kind not in KINDS:
        raise ValueError('Conexão de banco inválida.')
    base = os.environ.get('LOCALAPPDATA')
    if not base:
        raise ValueError('O armazenamento protegido do Windows não está disponível.')
    scope = hashlib.sha256(os.path.normcase(str(Path(directory).resolve())).encode('utf-8')).hexdigest()[:24]
    return Path(base) / 'ConciliadorContabil' / 'connections' / scope / (kind + '.dpapi')


def enabled(directory, kind):
    try:
        return location(directory, kind).is_file()
    except ValueError:
        return False


def identity(settings):
    return {key: str(settings.get(key, 5432 if key == 'port' else '')).strip() for key in FIELDS}


def save(directory, kind, settings, password):
    if not isinstance(password, str) or not password:
        raise ValueError('Informe a senha antes de ativar o login automático.')
    path = location(directory, kind)
    protected = crypt(json.dumps({'version': 1, 'kind': kind, 'settings': identity(settings), 'password': password}, ensure_ascii=False).encode('utf-8'))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=kind + '-', suffix='.tmp', delete=False) as output:
            temporary = Path(output.name)
            output.write(protected)
        temporary.replace(path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def forget(directory, kind):
    location(directory, kind).unlink(missing_ok=True)


def restore(directory, kind, settings):
    path = location(directory, kind)
    if not path.exists():
        return {'enabled': False, 'connected': False}
    try:
        saved = json.loads(crypt(path.read_bytes(), decrypt=True).decode('utf-8'))
        if saved.get('version') != 1 or saved.get('kind') != kind or saved.get('settings') != identity(settings):
            return {'enabled': True, 'connected': False, 'error': 'A configuração do banco mudou. Ative o login automático novamente.'}
        password = saved['password']
        if not isinstance(password, str) or not password:
            raise ValueError('Invalid saved password')
    except Exception:
        return {'enabled': True, 'connected': False, 'error': 'Não foi possível recuperar a senha salva. Informe a senha novamente.'}
    from .alterdata import diagnose
    try:
        diagnose(settings, password)
    except Exception:
        return {'enabled': True, 'connected': False, 'password': password, 'error': 'Não foi possível conectar automaticamente. Verifique a rede ou atualize a senha.'}
    return {'enabled': True, 'connected': True, 'password': password}
