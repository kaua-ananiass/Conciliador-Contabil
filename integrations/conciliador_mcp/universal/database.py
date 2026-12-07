from contextlib import contextmanager
from datetime import date,datetime
from decimal import Decimal
import hashlib
import json
import getpass
import os
from pathlib import Path
import threading
import time
import uuid
from psycopg2 import sql
from .policy import Policy,identifier,SENSITIVE

GATE=threading.BoundedSemaphore(2)
ROLE_CACHE={}

def exact_json(con):
    from psycopg2.extras import register_default_json,register_default_jsonb
    decode=lambda raw:json.loads(raw,parse_float=Decimal)
    register_default_json(con,loads=decode);register_default_jsonb(con,loads=decode)

def value(v):
    if isinstance(v,(datetime,date)):return v.isoformat()
    if isinstance(v,Decimal):return str(v)
    if isinstance(v,(bytes,memoryview)):
        import base64
        return {'encoding':'base64','data':base64.b64encode(bytes(v)).decode()}
    if isinstance(v,dict):return {str(k):value(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [value(x) for x in v]
    if v is None or isinstance(v,(str,int,bool,float)):return v
    return str(v)

def execute_read(cursor,statement):
    """Valores do SELECT final são parâmetros do driver, inclusive filtros e escopo."""
    import sqlglot
    from sqlglot import exp
    tree=sqlglot.parse_one(statement,read='postgres');params={};prefix='mcp_'+uuid.uuid4().hex+'_'
    for node in list(tree.find_all(exp.Literal)):
        key=prefix+str(len(params))
        params[key]=node.this if node.is_string else (Decimal(node.this) if any(c in node.this.lower() for c in '.e') else int(node.this))
        node.replace(exp.Placeholder(this=key))
    query=tree.sql(dialect='postgres').replace('%','%%')
    for name in params:query=query.replace('%%('+name+')s','%('+name+')s')
    cursor.execute(query,params)

def data_dir():
    return Path(os.environ.get('ADEN_MCP_DATA',Path(os.environ.get('LOCALAPPDATA',Path.home()))/'ConciliadorMCP'))

def audit(company,operation,result,rows=0,query='',error_type=''):
    directory=data_dir();directory.mkdir(parents=True,exist_ok=True)
    path=directory/'consultas-auditoria.jsonl'
    if path.exists() and (path.stat().st_size>2_000_000 or time.time()-getattr(path.stat(),'st_birthtime',path.stat().st_ctime)>7*86400):
        old=directory/'consultas-auditoria.anterior.jsonl';old.unlink(missing_ok=True);path.replace(old)
    record=dict(usuario_servico=getpass.getuser(),usuario_postgresql=os.environ.get('ADEN_DB_USER',''),empresa=company,
        horario=datetime.now().astimezone().isoformat(),operacao=operation,resultado=result,linhas=rows,
        consulta_sha256=hashlib.sha256(query.encode()).hexdigest() if query else None,erro_tipo=error_type or None)
    with path.open('a',encoding='utf-8') as out:out.write(json.dumps(record,ensure_ascii=False)+'\n')

def verify_role(con,require_readonly=True):
    """Nunca admite principal administrativo; o modo controlado aceita conta operacional."""
    with con.cursor() as cur:
        cur.execute('SELECT current_database(),current_user,rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_catalog.pg_roles WHERE rolname=current_user')
        row=cur.fetchone()
        if not row or any(row[2:]):raise ValueError('As consultas universais exigem uma conta sem privilégios administrativos. Use uma conta operacional, como a já configurada no Alterdata, ou um principal dedicado de leitura.')
        if not require_readonly:return dict(usuario=row[1],modo='sessao_leitura_controlada')
        key=(os.environ.get('ADEN_DB_HOST',''),os.environ.get('ADEN_DB_PORT','5432'),row[0],row[1])
        if ROLE_CACHE.get(key,0)>time.monotonic():return
        cur.execute("""SELECT EXISTS(SELECT 1 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
            WHERE c.relkind IN ('r','v','m','p','f') AND n.nspname NOT LIKE 'pg_%' AND n.nspname<>'information_schema'
            AND (pg_catalog.has_table_privilege(current_user,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
            OR pg_catalog.has_any_column_privilege(current_user,c.oid,'INSERT,UPDATE,REFERENCES')))""")
        if cur.fetchone()[0]:raise ValueError('O usuário PostgreSQL possui permissões de escrita. Configure um principal dedicado com SELECT antes de usar consultas universais.')
        ROLE_CACHE[key]=time.monotonic()+30

@contextmanager
def session(connector,company,operation,query=''):
    if not GATE.acquire(blocking=False):raise ValueError('Duas consultas já estão em andamento. Aguarde a conclusão.')
    con=None;state={'rows':0}
    try:
        policy=Policy();company=policy.company(company)
        con=connector();con.rollback();con.set_session(isolation_level='REPEATABLE READ',readonly=True,autocommit=False)
        with con.cursor() as cur:
            cur.execute("SET LOCAL search_path TO pg_catalog")
            cur.execute("SET LOCAL work_mem TO '8MB'")
            cur.execute("SELECT current_setting('transaction_read_only')")
            if cur.fetchone()[0]!='on':raise ValueError('Transação somente leitura não confirmada.')
        verify_role(con,require_readonly=policy.require_readonly_role)
        exact_json(con)
        catalog=Catalog(con,policy,company)
        yield con,catalog,state
        audit(company,operation,'sucesso',state['rows'],query)
    except Exception as error:
        audit(company,operation,'falha',state['rows'],query,type(error).__name__)
        raise
    finally:
        if con is not None:
            try:con.rollback()
            finally:con.close()
        GATE.release()

class Catalog:
    def __init__(self,connection,policy,company):
        self.con=connection;self.policy=policy;self.company=policy.company(company);self.cache={}

    def literal(self,v):return sql.Literal(v).as_string(self.con)
    def name(self,*names):return sql.Identifier(*(identifier(n) for n in names)).as_string(self.con)

    def tables(self,schema=None):
        schemas=[schema] if schema else self.policy.schemas
        if any(s not in self.policy.schemas for s in schemas):raise ValueError('Schema não autorizado.')
        with self.con.cursor() as cur:
            cur.execute("SELECT n.nspname,c.relname,c.relkind FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=ANY(%s) AND c.relkind IN ('r','p','v','m') AND pg_catalog.has_any_column_privilege(current_user,c.oid,'SELECT') ORDER BY n.nspname,c.relname",(schemas,))
            rows=cur.fetchall()
        result=[]
        for s,t,kind in rows:
            try:
                rule=self.policy.rule(s,t,self.company)
                if kind in ('v','m') and not rule.get('view_validada'):continue
            except ValueError:continue
            result.append(dict(schema=s,tabela=t,tipo={'r':'tabela','p':'particionada','v':'view','m':'view_materializada'}[kind]))
        return result

    def describe(self,schema,table):
        key=(schema,table)
        if key in self.cache:return self.cache[key]
        rule=self.policy.rule(schema,table,self.company)
        with self.con.cursor() as cur:
            cur.execute("""SELECT c.column_name,c.data_type,c.udt_name,c.is_nullable,c.column_default,c.ordinal_position,
                c.numeric_precision,c.numeric_scale,pg_catalog.col_description(pc.oid,c.ordinal_position),pc.relkind
                FROM information_schema.columns c JOIN pg_catalog.pg_namespace pn ON pn.nspname=c.table_schema
                JOIN pg_catalog.pg_class pc ON pc.relnamespace=pn.oid AND pc.relname=c.table_name
                WHERE c.table_schema=%s AND c.table_name=%s ORDER BY c.ordinal_position""",key)
            rows=cur.fetchall()
        if not rows:raise ValueError('Tabela inexistente ou sem permissão de leitura.')
        if rows[0][-1] in ('v','m') and not rule.get('view_validada'):raise ValueError('A view precisa ser validada pelo administrador antes de ser autorizada.')
        raw=[dict(name=r[0],data_type=r[1],udt_name=r[2],nullable=r[3]=='YES',default=r[4],position=r[5],precision=r[6],scale=r[7],comment=r[8],sql_type='TEXT' if r[1] in ('USER-DEFINED','ARRAY','xml') else r[1]) for r in rows]
        # Tipos com funções de saída personalizadas não entram automaticamente.
        safe=[r for r in raw if r['data_type']!='USER-DEFINED']
        columns=self.policy.columns(schema,table,self.company,safe)
        keys=[]
        with self.con.cursor() as cur:
            cur.execute("""SELECT a.attname FROM pg_catalog.pg_index i JOIN pg_catalog.pg_class t ON t.oid=i.indrelid
                JOIN pg_catalog.pg_namespace n ON n.oid=t.relnamespace JOIN pg_catalog.pg_attribute a ON a.attrelid=t.oid AND a.attnum=ANY(i.indkey)
                WHERE n.nspname=%s AND t.relname=%s AND i.indisprimary ORDER BY array_position(i.indkey::smallint[],a.attnum)""",key)
            keys=[r[0] for r in cur.fetchall()]
        permitted={c['name'] for c in columns}
        keys=keys if all(k in permitted for k in keys) else []
        info=dict(schema=schema,tabela=table,columns=columns,primary_key=keys,colunas_ocultas=len(raw)-len(columns),
            rastreabilidade={'empresa':self.company,'origem':schema+'.'+table},escopo=rule)
        self.cache[key]=info;return info

    def predicate(self,schema,table,rule,seen=None):
        seen=set(seen or ())
        if (schema,table) in seen or len(seen)>4:raise ValueError('Ciclo ou excesso de vínculos na política.')
        seen.add((schema,table));c=self.company
        if rule.get('tabela_empresa') or rule.get('global'):return 'TRUE'
        if rule.get('empresa_coluna'):return self.name(rule['empresa_coluna'])+' = '+str(c)
        if rule.get('plano_coluna'):
            return self.name(rule['plano_coluna'])+f' IN (SELECT idplanodecontas FROM wcont.empcont WHERE idempresa={c})'
        if rule.get('participantes_entrada'):
            # Cadastro é global; somente participantes ligados à empresa podem sair.
            table_name='m'+f'{c:05d}'
            self.policy.rule('wfiscal',table_name,c)
            return f'cdfornecedor IN (SELECT idcodforcli FROM wfiscal.{table_name} WHERE sttipo=\'E\' UNION SELECT idfornecedor FROM wfiscal.isstomador WHERE idempresa={c})'
        link=rule.get('vinculo')
        if isinstance(link,dict):
            parent_s,parent_t=identifier(link['schema']),identifier(link['tabela'].replace('{empresa}',f'{c:05d}'))
            parent_rule=self.policy.rule(parent_s,parent_t,c)
            parent=self.predicate(parent_s,parent_t,parent_rule,seen)
            return self.name(link['coluna'])+' IN (SELECT '+self.name(link['coluna_destino'])+' FROM '+self.name(parent_s,parent_t)+' WHERE '+parent+')'
        raise ValueError('Escopo da tabela não configurado.')

    def shield_sql(self,schema,table,info=None):
        info=info or self.describe(schema,table)
        projection=', '.join(self.name(c['name']) for c in info['columns'])
        return 'SELECT '+projection+' FROM '+self.name(schema,table)+' WHERE '+self.predicate(schema,table,info['escopo'])

def fetch_page(con,catalog,statement,sources,page=0,size=100,count=False):
    maximum=catalog.policy.limit('pagina',1000,5000)
    if type(page) is not int or not 0<=page<=1000000 or type(size) is not int or not 1<=size<=maximum:raise ValueError('Paginação inválida; tamanho máximo: '+str(maximum))
    ceiling=catalog.policy.limit('resposta_bytes',1000000,5000000);used=0;records=[]
    with con.cursor(name='page_'+uuid.uuid4().hex) as cur:
        execute_read(cur,'SELECT * FROM ('+statement+') AS resultado_mcp OFFSET '+str(page*size)+' LIMIT '+str(size+1))
        first=cur.fetchmany(1)
        columns=[r[0] for r in cur.description]
        if len(set(columns))!=len(columns):raise ValueError('Atribua aliases únicos às colunas de resultado.')
        batch=first;more=False;total=None
        while batch:
            if len(records)>=size:more=True;break
            record={k:value(v) for k,v in zip(columns,batch[0])};used+=len(json.dumps(record,ensure_ascii=False).encode())
            if used>ceiling:raise ValueError('Página excede o limite de bytes. Reduza tamanho_pagina, selecione colunas ou use exportar_dados. Nenhuma linha foi omitida silenciosamente.')
            records.append(record);batch=cur.fetchmany(1)
    if count:
        with con.cursor() as cur:execute_read(cur,'SELECT count(*) FROM ('+statement+') AS contagem_mcp');total=cur.fetchone()[0]
    return dict(empresa=catalog.company,colunas=columns,registros=records,pagina=page,tamanho_pagina=size,total=total,
        ha_mais=more,proxima_pagina=page+1 if more else None,parcial=more,tabelas_consultadas=sources,
        precisao='Decimal retornado como texto exato; datas ISO; NULL preservado. Nenhuma exclusão comercial de canceladas/duplicadas.',
        consistencia='REPEATABLE READ nesta chamada. Use exportação para snapshot único de todas as linhas; páginas de chamadas diferentes podem refletir alterações da origem.')
