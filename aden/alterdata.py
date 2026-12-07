"""Investigação de catálogo PostgreSQL. Nunca executa SQL fornecido pelo usuário."""
import json

CATALOG_SQL="""
SELECT c.table_schema, c.table_name, c.column_name, c.data_type, c.ordinal_position
FROM information_schema.columns c
WHERE c.table_schema NOT IN ('pg_catalog','information_schema')
  AND c.table_schema NOT LIKE 'pg_toast%%'
  AND (lower(c.table_name) LIKE '%%plano%%'
       OR lower(c.table_name) LIKE '%%conta%%'
       OR lower(c.table_name) LIKE '%%empresa%%')
ORDER BY c.table_schema, c.table_name, c.ordinal_position
LIMIT 2501
"""

def diagnose(settings,password,connect=None):
    if connect is None:
        import psycopg2
        connect=psycopg2.connect
    required=('host','dbname','user')
    if any(not str(settings.get(k,'')).strip() for k in required):raise ValueError('Informe servidor, banco e usuário.')
    port=int(settings.get('port',5432))
    if not 1<=port<=65535:raise ValueError('Porta inválida.')
    if settings.get('sslmode','prefer') not in ('prefer','require','verify-full','disable'):raise ValueError('Modo SSL inválido.')
    connection=None
    try:
        connection=connect(host=settings['host'],port=port,dbname=settings['dbname'],user=settings['user'],password=password,sslmode=settings.get('sslmode','prefer'),connect_timeout=5,application_name='AdenMapeador-diagnostico',options='-c default_transaction_read_only=on -c statement_timeout=15000')
        connection.set_session(readonly=True,autocommit=False)
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), current_user, current_setting('server_version'), current_setting('transaction_read_only')")
            database,user,version,readonly=cursor.fetchone()
            if readonly!='on':raise ValueError('O servidor não confirmou a transação somente leitura.')
            # Consulta estática de catálogo. Sem amostras de funcionários ou lançamentos.
            cursor.execute(CATALOG_SQL)
            raw=cursor.fetchall()
        connection.rollback()
        return {'database':database,'user':user,'server_version':version,'read_only':True,'truncated':len(raw)>2500,'columns':[dict(zip(('schema','table','column','type','position'),r)) for r in raw[:2500]]}
    except Exception as error:
        message=str(error)
        if password:message=message.replace(password,'[senha omitida]')
        raise ValueError(message or 'Não foi possível conectar ao PostgreSQL.') from None
    finally:
        if connection is not None:connection.close()

def read_company_catalog(settings,password,connect=None):
    """Empresas do módulo contábil, sem depender de movimentos ou períodos."""
    if connect is None:
        import psycopg2
        connect=psycopg2.connect
    connection=None
    try:
        connection=connect(**{k:settings[k] for k in ('host','port','dbname','user','sslmode') if k in settings},password=password,connect_timeout=5,application_name='AdenMapeador-empresas',options='-c default_transaction_read_only=on -c statement_timeout=15000')
        connection.set_client_encoding('UTF8');connection.set_session(readonly=True,autocommit=False)
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('transaction_read_only')")
            if cursor.fetchone()[0]!='on':raise ValueError('Transação somente leitura não confirmada.')
            cursor.execute('''SELECT DISTINCT e.cdempresa,e.nmempresa,e.nrcgc,x.idplanodecontas,p.nmplanodecontas
                FROM wphd.empresa e JOIN wcont.empcont x ON x.idempresa=e.cdempresa
                LEFT JOIN wcont.pcont p ON p.idplanodecontas=x.idplanodecontas
                ORDER BY e.cdempresa,x.idplanodecontas''')
            rows=cursor.fetchall()
        connection.rollback();companies={}
        for code,name,tax,plan,name_plan in rows:
            company=companies.setdefault(str(code),dict(external_company=str(code),company_name=str(name or '').strip(),tax_id=str(tax or '').strip(),plans=[]))
            if plan is not None and name_plan:
                company['plans'].append(dict(external_plan=str(plan),plan_name=str(name_plan).strip()))
        return dict(companies=list(companies.values()),read_only=True)
    except Exception as error:
        message=str(error)
        if password:message=message.replace(password,'[senha omitida]')
        raise ValueError(message or 'Não foi possível ler as empresas do Contábil.') from None
    finally:
        if connection is not None:connection.close()

def save_profile(path,settings):
    # Lista permitida: senha, DSN ou tokens nunca são persistidos.
    safe={k:settings[k] for k in ('host','port','dbname','user','sslmode') if k in settings}
    path.write_text(json.dumps(safe,ensure_ascii=False,indent=2),encoding='utf-8')

def read_company_plan(settings,password,company_code,connect=None,*,external_plan=None):
    """Leiaute confirmado em 16/11/2026; empresa → empcont → pcont → contas."""
    if connect is None:
        import psycopg2
        connect=psycopg2.connect
    connection=None
    try:
        connection=connect(host=settings['host'],port=int(settings.get('port',5432)),dbname=settings['dbname'],user=settings['user'],password=password,sslmode=settings.get('sslmode','prefer'),connect_timeout=5,application_name='AdenMapeador-plano',options='-c default_transaction_read_only=on -c statement_timeout=15000')
        connection.set_client_encoding('UTF8');connection.set_session(readonly=True,autocommit=False)
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('transaction_read_only')")
            if cursor.fetchone()[0]!='on':raise ValueError('Transação somente leitura não confirmada.')
            query='''SELECT e.cdempresa,e.nmempresa,e.nrcgc,x.idplanodecontas,p.nmplanodecontas
                FROM wphd.empresa e JOIN wcont.empcont x ON x.idempresa=e.cdempresa
                JOIN wcont.pcont p ON p.idplanodecontas=x.idplanodecontas WHERE e.cdempresa=%s'''
            params=[int(company_code)]
            if external_plan:
                query+=' AND x.idplanodecontas=%s';params.append(int(external_plan))
            cursor.execute(query,tuple(params))
            matches=cursor.fetchall()
            if len(matches)!=1:raise ValueError('A empresa não possui um único plano vinculado. Confira o cadastro no Alterdata.')
            external_company,name,tax_id,plan_id,plan_name=matches[0]
            cursor.execute('SELECT a.* FROM wcont.contas a WHERE a.idplanodecontas=%s ORDER BY a.cdclassinterna,a.idconta',(plan_id,))
            columns=[c[0] for c in cursor.description];raw=[dict(zip(columns,r)) for r in cursor.fetchall()]
        connection.rollback()
        required={'idconta','idplanodecontas','cdchamada','cdclassinterna','nmconta','tpconta','idorigem','stobrigccusto'}
        if not required<=set(columns):raise ValueError('O cadastro mudou de estrutura; sincronização interrompida para revisão.')
        if not raw:raise ValueError('O plano vinculado não possui contas visíveis.')
        accounts=[];codes=set()
        for row in raw:
            code=str(row['cdchamada'] or '').strip()
            if not code or code in codes:raise ValueError('O plano possui chamada vazia ou duplicada. Revise antes da importação.')
            codes.add(code)
            accounts.append({'code':code,'classification':str(row['cdclassinterna'] or '').strip(),'description':str(row['nmconta'] or '').strip(),'kind':{'A':'analitica','S':'sintetica'}.get(row['tpconta'],str(row['tpconta'] or '')),'nature':{'D':'Devedora','C':'Credora'}.get(row['idorigem'],str(row['idorigem'] or '')),'cost_center':'Obrigatório' if row['stobrigccusto'] else '', 'external_id':str(row['idconta']),'source_json':json.dumps(row,ensure_ascii=False,default=str),'active':True})
        return {'external_company':str(external_company),'company_name':name.strip(),'tax_id':tax_id,'external_plan':str(plan_id),'plan_name':plan_name.strip(),'accounts':accounts,'read_only':True}
    except Exception as error:
        message=str(error)
        if password:message=message.replace(password,'[senha omitida]')
        raise ValueError(message) from None
    finally:
        if connection is not None:connection.close()


def read_company_history(settings,password,company_code,start_date,end_date,connect=None,*,document='',supplier_name='',limit=None,offset=0):
    """Movimentos mvNNNNN: sinal negativo = débito, confirmado contra sd00219 em 17/11/2026."""
    from datetime import timedelta
    from psycopg2 import sql
    from .domain import parse_date,money
    start,end=parse_date(start_date),parse_date(end_date)
    if not start or not end or start>end:raise ValueError('Informe um período de histórico válido.')
    if limit is not None and (type(limit) is not int or not 1<=limit<=100 or type(offset) is not int or not 0<=offset<=100000):raise ValueError('Paginação contábil inválida.')
    if not all(isinstance(v,str) and len(v)<=150 for v in (document,supplier_name)):raise ValueError('Filtro contábil inválido.')
    code=int(company_code)
    if not 1<=code<=99999:raise ValueError('Código de empresa inválido.')
    # Também confirma empresa, CNPJ e plano pelo vínculo real do Alterdata.
    plan=read_company_plan(settings,password,code,connect=connect)
    if connect is None:
        import psycopg2
        connect=psycopg2.connect
    connection=None
    try:
        connection=connect(host=settings['host'],port=int(settings.get('port',5432)),dbname=settings['dbname'],user=settings['user'],password=password,sslmode=settings.get('sslmode','prefer'),connect_timeout=5,application_name='AdenMapeador-historicos',options='-c default_transaction_read_only=on -c statement_timeout=30000')
        connection.set_client_encoding('UTF8');connection.set_session(readonly=True,autocommit=False)
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('transaction_read_only')")
            if cursor.fetchone()[0]!='on':raise ValueError('Transação somente leitura não confirmada.')
            table=f'mv{code:05d}'
            cursor.execute('SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s',('wcont',table))
            required={'idmovimento','idlote','idlotelancamento','dtlancamento','vllancamento','idconta','idcontrapartida','dshistorico','dsdocumento'}
            if not required<={r[0] for r in cursor.fetchall()}:raise ValueError('A tabela de movimentos desta empresa precisa de conferência de estrutura.')
            filters=sql.SQL('');extra=[]
            if document:
                filters+=sql.SQL(' AND btrim(m.dsdocumento)=%s');extra.append(document)
            if supplier_name:
                from .fiscal import supplier_terms,LEGAL_WORDS,COMMON_WORDS
                words=[w for w in supplier_terms(supplier_name) if w not in LEGAL_WORDS]
                distinct=[w for w in words if w not in COMMON_WORDS]
                if not distinct:raise ValueError('Informe uma palavra identificável do fornecedor no histórico.')
                for word in distinct[:6]:
                    filters+=sql.SQL(' AND m.dshistorico ILIKE %s');extra.append('%'+word.replace('%','\\%').replace('_','\\_')+'%')
            query=sql.SQL('''SELECT m.idmovimento,m.idlote,m.idlotelancamento,m.dtlancamento,m.vllancamento,
                a.cdchamada,a.nmconta,b.cdchamada,m.dshistorico,m.dsdocumento
                FROM {} m JOIN wcont.contas a ON a.idconta=m.idconta AND a.idplanodecontas=%s
                LEFT JOIN wcont.contas b ON b.idconta=m.idcontrapartida AND b.idplanodecontas=%s
                WHERE m.dtlancamento>=%s AND m.dtlancamento<%s {}
                ORDER BY m.dtlancamento,m.idmovimento {}''').format(sql.Identifier('wcont',table),filters,sql.SQL('LIMIT %s OFFSET %s') if limit else sql.SQL('LIMIT 300001'))
            cursor.execute(query,(int(plan['external_plan']),int(plan['external_plan']),start,end+timedelta(days=1),*extra,*([limit+1,offset] if limit else [])))
            rows=cursor.fetchall()
        connection.rollback()
        if len(rows)>300000:raise ValueError('O período contém mais de 300 mil movimentos. Reduza o período e sincronize novamente; nada foi importado.')
        movements=[]
        for identifier,lote,posting,day,value,account,description,contra,history,document in (rows[:limit] if limit else rows):
            amount=money(value)
            if amount is None or not amount or not account or not history:continue
            movements.append(dict(movement_id=str(identifier),posting_key=str(lote)+'|'+str(posting),payment_date=parse_date(day),amount_cents=abs(amount),side='debit' if amount<0 else 'credit',account_code=str(account).strip(),account_description=str(description or '').strip(),contra_code=str(contra or '').strip(),history=str(history),document=str(document or '')))
        return {k:v for k,v in plan.items() if k!='accounts'}|dict(movements=movements,start_date=start,end_date=end,read_only=True,source_table='wcont.'+table,has_more=bool(limit and len(rows)>limit))
    except Exception as error:
        message=str(error)
        if password:message=message.replace(password,'[senha omitida]')
        raise ValueError(message or 'Não foi possível consultar os históricos.') from None
    finally:
        if connection is not None:connection.close()
