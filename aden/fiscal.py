"""Consulta unificada das áreas fiscais do Alterdata, somente leitura."""
import re
from datetime import date
from difflib import SequenceMatcher
from .domain import money,parse_date,normalize

def supplier_terms(value):
    name=normalize(value)
    if len(name)<3 or len(name)>150:raise ValueError('Informe pelo menos 3 caracteres do nome do fornecedor (máximo 150).')
    terms=list(dict.fromkeys(name.split()))
    if len(terms)>12:raise ValueError('Use até 12 palavras para pesquisar o fornecedor.')
    return terms

LEGAL_WORDS={'de','da','do','das','dos','e','ltda','limitada','me','epp','sa','s','a'}
COMMON_WORDS={'comercial','comercio','produtos','produto','servicos','servico','distribuidora','distribuidor','renovadora','pneus','pneu','auto','posto','postos','industria','automotivos','automotivo','transportes','transporte'}

def similar_suppliers(query,candidates):
    """Classifica nomes da empresa consultada. Similaridade textual não prova identidade."""
    terms=[t for t in supplier_terms(query) if t not in LEGAL_WORDS]
    if not terms:raise ValueError('Informe uma parte identificável do nome, além de LTDA, ME ou outras terminações.')
    distinctive=[t for t in terms if t not in COMMON_WORDS]
    ranked=[]
    for code,name,tax_id in candidates:
        words=[w for w in normalize(name).split() if w not in LEGAL_WORDS]
        if not words:continue
        def similarity(term,word):
            if term==word:return 1.0
            if min(len(term),len(word))>=3 and (term.startswith(word) or word.startswith(term)):return .9
            if min(len(term),len(word))>=4:
                ratio=SequenceMatcher(None,term,word).ratio()
                if ratio>=.8:return ratio
            return 0.0
        matches={term:max(similarity(term,word) for word in words) for term in terms}
        # Palavras genéricas não podem, sozinhas, substituir o nome distintivo.
        if distinctive and not any(matches[t]>=.8 for t in distinctive):continue
        weights={term:(.35 if term in COMMON_WORDS else 3.0) for term in terms}
        score=sum(weights[t]*matches[t] for t in terms)/sum(weights.values())
        if score<.65:continue
        ranked.append(dict(code=str(code),name=str(name),tax_id=str(tax_id or ''),score=round(score,4),kind='Palavras encontradas' if all(matches[t]==1 for t in terms) else 'Nome semelhante'))
    return sorted(ranked,key=lambda r:(-r['score'],r['name'],r['code']))

def invoice_number(value):
    raw=str(value or '').strip()
    if not raw:return ''
    if not re.fullmatch(r'[0-9]{1,30}',raw):
        raise ValueError('Para consultar no fiscal, informe somente o número da nota (sem NF, série ou parcela).')
    return raw.lstrip('0') or '0'

def fiscal_period(start='',end=''):
    """Datas ISO inclusivas, sempre em par; sem limite artificial de um exercício."""
    if not start and not end:return None,None
    if not start or not end:raise ValueError('Informe data inicial e data final juntas.')
    if not all(isinstance(v,str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',v) for v in (start,end)):
        raise ValueError('Use datas válidas no formato AAAA-MM-DD.')
    try:begin,finish=date.fromisoformat(start),date.fromisoformat(end)
    except ValueError:raise ValueError('Use datas válidas no formato AAAA-MM-DD.') from None
    if begin>finish:raise ValueError('A data inicial não pode ser posterior à data final.')
    return begin,finish


def find_fiscal_notes(settings,password,company_code,document='',tax_id='',connect=None,*,supplier_name=None,offset=0,document_prefix=False,direction='all',date_start='',date_end='',sort='default'):
    """Pesquisa as fontes fiscais da empresa com paginação de 100 registros."""
    from psycopg2 import sql
    from .fiscal_sources import fiscal_union,FIELDS
    orders = {
        'date_asc': 'COALESCE(issue_date,reference_date) ASC NULLS LAST,source_table,id',
        'date_desc': 'COALESCE(issue_date,reference_date) DESC NULLS LAST,source_table,id',
        'amount_asc': 'amount ASC NULLS LAST,reference_date DESC NULLS LAST,source_table,id',
        'amount_desc': 'amount DESC NULLS LAST,reference_date DESC NULLS LAST,source_table,id',
    }
    if not isinstance(sort,str) or sort not in ('default',*orders):raise ValueError('Ordenação fiscal inválida.')
    company=str(company_code or '').strip()
    if direction not in ('all','incoming','outgoing'):raise ValueError('Tipo de nota inválido.')
    if not re.fullmatch(r'[0-9]{1,5}',company) or not 1<=int(company)<=99999:raise ValueError('Vincule a empresa atual ao código do Alterdata antes de consultar o fiscal.')
    if type(offset) is not int or not 0<=offset<=10000000:raise ValueError('Página da pesquisa fiscal inválida.')
    period_start,period_end=fiscal_period(date_start,date_end)
    number=invoice_number(document)
    terms=supplier_terms(supplier_name) if supplier_name is not None else []
    if connect is None:
        import psycopg2
        connect=psycopg2.connect
    connection=None
    try:
        connection=connect(**{k:settings[k] for k in ('host','port','dbname','user','sslmode') if k in settings},password=password,connect_timeout=5,application_name='AdenMapeador-fiscal',options='-c default_transaction_read_only=on -c statement_timeout=15000')
        connection.set_client_encoding('UTF8');connection.set_session(readonly=True,autocommit=False)
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('transaction_read_only')")
            if cursor.fetchone()[0]!='on':raise ValueError('O fiscal não confirmou a transação somente leitura.')
            cursor.execute('SELECT cdempresa,nmempresa,nrcgc FROM wphd.empresa WHERE cdempresa=%s',(int(company),));matches=cursor.fetchall()
            if len(matches)!=1:raise ValueError('Empresa não encontrada no banco fiscal. Confira o vínculo no Alterdata.')
            code,name,source_tax=matches[0];digits=lambda s:re.sub(r'\D','',str(s or ''))
            if digits(tax_id) and digits(source_tax)!=digits(tax_id):raise ValueError('O CNPJ do fiscal é diferente da empresa atual. Consulta interrompida.')
            union,scope,available,unavailable,warnings=fiscal_union(cursor,company,direction=direction)
            prefix=sql.SQL('WITH fiscal AS ({}) ').format(union);matched_suppliers=[];params=[];ranking=sql.SQL('')
            period=sql.SQL("reference_date >= %s AND reference_date < %s::date + INTERVAL '1 day'") if period_start else sql.SQL('TRUE')
            period_params=[period_start,period_end] if period_start else []
            condition=sql.SQL('TRUE' if period_start else 'FALSE')
            if terms:
                condition=sql.SQL('FALSE')
                cursor.execute(prefix+sql.SQL("SELECT DISTINCT party_key,COALESCE(supplier,''),COALESCE(supplier_tax_id,'') FROM fiscal WHERE ({}) AND COALESCE(supplier,'')<>'' ORDER BY party_key LIMIT 5001").format(period),[*scope,*period_params]);candidates=cursor.fetchall()
                if len(candidates)>5000:raise ValueError('Mais de 5.000 participantes nas fontes desta empresa. A pesquisa por nome precisa de revisão; use a consulta por número.')
                matched_suppliers=similar_suppliers(supplier_name,candidates)
                if matched_suppliers:
                    ids=[m['code'] for m in matched_suppliers];condition=sql.SQL('party_key=ANY(%s::text[])');params=[ids];ranking=sql.SQL('array_position(%s::text[],party_key), ')
            if number:
                if document_prefix:
                    number_condition=sql.SQL("COALESCE(NULLIF(ltrim(btrim(number),'0'),''),'0') LIKE %s")
                    number_params=[number+'%']
                else:
                    number_condition=sql.SQL("""(number IS NOT NULL AND btrim(number)<>'' AND COALESCE(NULLIF(ltrim(btrim(number),'0'),''),'0')=%s) OR
                    CASE WHEN number ~ '^[0-9]{1,30}$' AND number_end ~ '^[0-9]{1,30}$'
                    THEN %s::numeric BETWEEN number::numeric AND number_end::numeric ELSE FALSE END""");number_params=[number,number]
                condition=sql.SQL('({}) AND ({})').format(condition,number_condition) if terms else number_condition
                params+=number_params
            if period_start:
                condition=sql.SQL('({}) AND ({})').format(condition,period)
                params+=period_params
            ordering = ranking+sql.SQL('reference_date DESC NULLS LAST,source_table,id') if sort=='default' else sql.SQL(orders[sort])
            rank_params = [ids] if sort=='default' and terms and matched_suppliers else []
            cursor.execute(prefix+sql.SQL('SELECT fiscal.*,COUNT(*) OVER() AS total_count FROM fiscal WHERE ({}) ORDER BY {} OFFSET %s LIMIT 101').format(condition,ordering),[*scope,*params,*rank_params,offset]);rows=cursor.fetchall()
            total_count=int(rows[0][-1]) if rows else 0
            if not rows and offset:
                cursor.execute(prefix+sql.SQL('SELECT COUNT(*) FROM fiscal WHERE ({})').format(condition),[*scope,*params])
                total_count=int(cursor.fetchone()[0])
        connection.rollback();notes=[];matches_by_code={m['code']:m for m in matched_suppliers}
        for row in rows[:100]:
            raw=dict(zip(FIELDS,row));note={k:str(raw[k] or '') for k in ('id','number','series','supplier_code','supplier_tax_id','cancelled','status','description','observation','source','source_table','source_type','number_end')}
            note['access_key']=str(raw['access_key']) if raw.get('access_key') is not None and str(raw['access_key']).strip() else None
            note['access_key_state']=raw.get('access_key_state') or 'column_unavailable'
            note['access_key_format_valid']=bool(note['access_key'] and re.fullmatch(r'[0-9]{44}',note['access_key']))
            note['supplier']=str(raw['supplier'] or 'Participante sem cadastro correspondente')
            for field in ('reference_date','issue_date','payment_date'):note[field]=parse_date(raw[field])
            for field in ('amount','net','iss','pis','cofins','csll','irrf','inss'):note[field+'_cents']=money(raw[field])
            note['record_key']=note['source_table']+':'+note['id'];note['fiscal_company_code']=str(code);end=note['number_end'];start=note['number']
            note['number_range']=bool(re.fullmatch(r'[0-9]{1,30}',start) and re.fullmatch(r'[0-9]{1,30}',end) and int(end)>int(start))
            match=matches_by_code.get(raw['party_key'])
            if match:note['name_match']=match['kind']
            notes.append(note)
        return dict(company_code=str(code),company_name=name.strip(),tax_id=str(source_tax or ''),document=number,supplier_query=str(supplier_name or '').strip(),date_start=period_start.isoformat() if period_start else '',date_end=period_end.isoformat() if period_end else '',date_field='reference_date',matched_suppliers=matched_suppliers,supplier_matches_truncated=False,source='Notas fiscais de entrada e saída + ISS, Receitas e Deduções',direction=direction,sources=available,unavailable_sources=unavailable,warnings=warnings,notes=notes,offset=offset,page_size=100,total_count=total_count,has_more=len(rows)>100,truncated=len(rows)>100,read_only=True)
    except Exception as error:
        message=str(error)
        if password:message=message.replace(password,'[senha omitida]')
        raise ValueError(message or 'Não foi possível consultar as notas do fiscal.') from None
    finally:
        if connection is not None:connection.close()

def fiscal_supplier_catalog(settings,password,company_code,tax_id='',connect=None):
    """Suppliers occurring in this company's invoices; clients/sales are excluded."""
    from psycopg2 import sql
    from .fiscal_sources import fiscal_union
    company=str(company_code or '').strip()
    if not re.fullmatch(r'[0-9]{1,5}',company) or not 1<=int(company)<=99999:
        raise ValueError('Vincule a empresa ao Alterdata para consultar os fornecedores.')
    if connect is None:
        import psycopg2
        connect=psycopg2.connect
    connection=None
    try:
        connection=connect(**{k:settings[k] for k in ('host','port','dbname','user','sslmode') if k in settings},password=password,connect_timeout=5,application_name='AdenStudio-fornecedores',options='-c default_transaction_read_only=on -c statement_timeout=15000')
        connection.set_client_encoding('UTF8');connection.set_session(readonly=True,autocommit=False)
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('transaction_read_only')")
            if cursor.fetchone()[0]!='on':raise ValueError('O fiscal não confirmou a transação somente leitura.')
            cursor.execute('SELECT cdempresa,nmempresa,nrcgc FROM wphd.empresa WHERE cdempresa=%s',(int(company),))
            matches=cursor.fetchall()
            if len(matches)!=1:raise ValueError('Empresa não encontrada no banco fiscal.')
            code,name,source_tax=matches[0];digits=lambda s:re.sub(r'\D','',str(s or ''))
            if digits(tax_id) and digits(source_tax)!=digits(tax_id):raise ValueError('O CNPJ do fiscal é diferente da empresa atual.')
            union,scope,available,unavailable,warnings=fiscal_union(cursor,company,direction='incoming')
            cursor.execute(sql.SQL('''WITH fiscal AS ({})
                SELECT party_key,btrim(supplier),COALESCE(supplier_tax_id,''),COUNT(*)
                FROM fiscal WHERE party_key LIKE 'F:%%' AND COALESCE(btrim(supplier),'')<>''
                GROUP BY party_key,btrim(supplier),COALESCE(supplier_tax_id,'')
                ORDER BY btrim(supplier),party_key LIMIT 20001''').format(union),scope)
            rows=cursor.fetchall()
        connection.rollback()
        return dict(company_code=str(code),read_only=True,suppliers=[dict(code=str(key)[2:],name=str(supplier),tax_id=str(tax or ''),notes_count=int(count),source='Fiscal') for key,supplier,tax,count in rows[:20000]],truncated=len(rows)>20000,warnings=warnings,unavailable_sources=unavailable,sources=available)
    except Exception as error:
        message=str(error)
        if password:message=message.replace(password,'[senha omitida]')
        raise ValueError(message or 'Não foi possível consultar os fornecedores do fiscal.') from None
    finally:
        if connection is not None:connection.close()
