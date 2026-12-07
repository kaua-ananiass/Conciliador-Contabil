"""Snapshots exportados, protegidos por DPAPI, TTL e recuperação pelo canal MCP."""
import base64
import csv
from datetime import datetime,timezone
import getpass
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import threading
import time
import uuid
from .database import data_dir,value,execute_read
from .policy import Policy

MIMES={'csv':'text/csv','json':'application/json','parquet':'application/vnd.apache.parquet'}
LOCK=threading.RLock()
STARTED=False

def folder():
    path=data_dir()/'exportacoes-mcp';path.mkdir(parents=True,exist_ok=True);return path

def actor():
    return hashlib.sha256('|'.join([getpass.getuser(),os.environ.get('ADEN_DB_HOST',''),os.environ.get('ADEN_DB_NAME',''),os.environ.get('ADEN_DB_USER','')]).encode()).hexdigest()

def paths(identifier):
    if not isinstance(identifier,str) or not re.fullmatch(r'[0-9a-f]{32}',identifier):raise ValueError('Identificador de exportação inválido.')
    return folder()/(identifier+'.json'),folder()/(identifier+'.dpapi')

def purge():
    with LOCK:
        for meta in folder().glob('*.json'):
            try:
                item=json.loads(meta.read_text(encoding='utf-8'))
                if item['expires']>time.time():continue
                _,data=paths(meta.stem);data.unlink(missing_ok=True);meta.unlink(missing_ok=True)
            except (ValueError,OSError,KeyError):
                if re.fullmatch(r'[0-9a-f]{32}',meta.stem) and time.time()-meta.stat().st_mtime>1800:
                    _,data=paths(meta.stem);data.unlink(missing_ok=True);meta.unlink(missing_ok=True)
        for blob in folder().glob('*.dpapi'):
            if re.fullmatch(r'[0-9a-f]{32}',blob.stem) and not blob.with_suffix('.json').exists() and time.time()-blob.stat().st_mtime>1800:blob.unlink(missing_ok=True)
        for temporary in folder().glob('*.tmp'):
            if time.time()-temporary.stat().st_mtime>180:temporary.unlink(missing_ok=True)

def _cleaner():
    while True:
        try:purge()
        except Exception:pass
        time.sleep(30)

def start_cleaner():
    global STARTED
    with LOCK:
        if STARTED:return
        STARTED=True;threading.Thread(target=_cleaner,name='mcp-export-expiration',daemon=True).start()

def protect(source,destination):
    import win32crypt
    with source.open('rb') as src,destination.open('wb') as dst:
        while block:=src.read(512*1024):
            protected=win32crypt.CryptProtectData(block,'Extração MCP',None,None,None,1)
            dst.write(struct.pack('>I',len(protected)));dst.write(protected)

def read_data(identifier,offset=0,size=None):
    _,path=paths(identifier);output=bytearray();position=0
    import win32crypt
    with path.open('rb') as stream:
        while header:=stream.read(4):
            if len(header)!=4:raise ValueError('Exportação corrompida.')
            length=struct.unpack('>I',header)[0]
            if length>1024*1024:raise ValueError('Exportação corrompida.')
            block=win32crypt.CryptUnprotectData(stream.read(length),None,None,None,1)[1]
            if position+len(block)>offset:
                begin=max(0,offset-position);end=None if size is None else begin+size-len(output)
                output.extend(block[begin:end])
                if size is not None and len(output)>=size:break
            position+=len(block)
    return bytes(output)

def metadata(identifier):
    purge();path,_=paths(identifier)
    if not path.exists():raise ValueError('Exportação inexistente ou expirada. Faça nova extração.')
    item=json.loads(path.read_text(encoding='utf-8'));policy=Policy()
    policy.company(item['empresa'])
    if item['actor']!=actor() or item['policy']!=policy.digest or item['expires']<=time.time():raise ValueError('Exportação não autorizada ou política alterada.')
    return item

def public(item):
    return {k:v for k,v in item.items() if k not in ('actor','policy','expires')}

def export(con,catalog,statement,sources,fmt):
    if fmt not in MIMES:raise ValueError('Formato deve ser csv, json ou parquet.')
    start_cleaner();purge();policy=catalog.policy
    cap=policy.limit('exportacao_bytes',25000000,100000000)
    lines=policy.limit('exportacao_linhas',500000,2000000)
    seconds=policy.limit('exportacao_segundos',90,120)
    ttl=policy.limit('expira_segundos',1800,86400)
    if sum(p.stat().st_size for p in folder().glob('*.dpapi'))>100000000:raise ValueError('Limite de armazenamento temporário atingido. Aguarde as exportações expirarem.')
    identifier=uuid.uuid4().hex;meta_path,blob_path=paths(identifier);total=0;started=time.monotonic();complete=False
    temporary=folder()/(identifier+'.tmp');parquet=None
    try:
        # Um único cursor e uma transação REPEATABLE READ para todo o arquivo.
        with con.cursor() as cur:cur.execute('SET LOCAL statement_timeout = %s',(seconds*1000,))
        with con.cursor(name='export_'+identifier) as cur:
            cur.itersize=1;execute_read(cur,statement);first=cur.fetchmany(1)
            columns=[d[0] for d in cur.description]
            if len(set(columns))!=len(columns):raise ValueError('Use aliases únicos nas colunas da exportação.')
            types=[dict(name=d[0],postgres_oid=d[1],precision=d[4],scale=d[5]) for d in cur.description]
            if fmt=='parquet':
                import pyarrow as pa
                import pyarrow.parquet as pq
                arrow_schema=pa.schema([(name,pa.string()) for name in columns])
                parquet=pq.ParquetWriter(temporary,arrow_schema,compression='snappy')
            out=temporary.open('w',encoding='utf-8',newline='') if fmt!='parquet' else None
            pending=[];pending_bytes=0
            def flush_parquet():
                nonlocal pending,pending_bytes
                if not pending:return
                arrays=[[None if row[i] is None else (str(row[i]) if not isinstance(row[i],(dict,list)) else json.dumps(row[i],ensure_ascii=False)) for row in pending] for i in range(len(columns))]
                parquet.write_table(pa.Table.from_arrays([pa.array(a,type=pa.string()) for a in arrays],schema=arrow_schema))
                pending=[];pending_bytes=0
            try:
                writer=csv.writer(out,lineterminator='\n') if fmt=='csv' else None
                if writer:writer.writerow([json.dumps(name,ensure_ascii=False) for name in columns])
                if fmt=='json':out.write('[')
                batch=first
                while batch:
                    for row in batch:
                        if total>=lines:raise ValueError('Extração excede o limite de linhas. Restrinja ou divida a consulta; nenhum arquivo parcial foi publicado.')
                        encoded=[value(v) for v in row]
                        if fmt=='parquet':pending.append(encoded);pending_bytes+=len(json.dumps(encoded,ensure_ascii=False).encode())
                        if writer:
                            # CSV: NULL=\N; strings são JSON strings, preservando vazio e evitando fórmula Excel.
                            writer.writerow(['\\N' if v is None else json.dumps(v,ensure_ascii=False) for v in encoded])
                        elif fmt=='json':
                            if total:out.write(',\n')
                            out.write(json.dumps(dict(zip(columns,encoded)),ensure_ascii=False))
                        total+=1
                    if fmt=='parquet' and (len(pending)>=256 or pending_bytes>=512*1024):flush_parquet()
                    if out:out.flush()
                    if temporary.stat().st_size>cap or time.monotonic()-started>seconds:raise ValueError('Extração excedeu o limite de bytes ou duração. Divida a consulta; nenhum arquivo parcial foi publicado.')
                    batch=cur.fetchmany(1)
                if fmt=='json':out.write(']')
                if fmt=='parquet':flush_parquet()
            finally:
                if out:out.close()
                if parquet:parquet.close();parquet=None
        size=temporary.stat().st_size
        if size>cap:raise ValueError('Arquivo excede o limite configurado; nenhum arquivo parcial publicado.')
        checksum=hashlib.sha256(temporary.read_bytes()).hexdigest()
        item=dict(id=identifier,nome='extracao-'+identifier+'.'+fmt,formato=fmt,mime=MIMES[fmt],bytes=size,linhas=total,
            empresa=catalog.company,colunas=types,origens=sources,criado_em=datetime.now(timezone.utc).isoformat(),
            expira_em=datetime.fromtimestamp(time.time()+ttl,timezone.utc).isoformat(),expires=time.time()+ttl,
            actor=actor(),policy=policy.digest,sha256=checksum,uri='conciliador://exportacoes/'+identifier,
            snapshot='REPEATABLE READ; arquivo completo de um único snapshot',parcial=False,
            convencoes='Decimais exatos em texto; datas ISO. CSV usa campos JSON e NULL=\\N; Parquet usa texto com NULL nativo. Tipos originais constam no manifesto.')
        protect(temporary,blob_path)
        meta_temporary=meta_path.with_suffix('.json.tmp');meta_temporary.write_text(json.dumps(item,ensure_ascii=False),encoding='utf-8');meta_temporary.replace(meta_path)
        complete=True;return public(item)
    finally:
        if parquet:parquet.close()
        temporary.unlink(missing_ok=True)
        meta_path.with_suffix('.json.tmp').unlink(missing_ok=True)
        if not complete:blob_path.unlink(missing_ok=True);meta_path.unlink(missing_ok=True)

def chunk(identifier,offset=0,size=12288):
    item=metadata(identifier)
    if type(offset) is not int or not 0<=offset<=item['bytes'] or type(size) is not int or not 1<=size<=12288:raise ValueError('Intervalo de arquivo inválido; máximo 12 KiB por bloco para evitar truncamento pelo chat.')
    block=read_data(identifier,offset,size);end=offset+len(block)
    summary={k:item[k] for k in ('id','nome','formato','mime','bytes','linhas','empresa','sha256','expira_em','uri')}
    return dict(arquivo=summary,offset=offset,bytes=len(block),encoding='base64',conteudo=base64.b64encode(block).decode(),proximo_offset=end if end<item['bytes'] else None,concluido=end>=item['bytes'])
