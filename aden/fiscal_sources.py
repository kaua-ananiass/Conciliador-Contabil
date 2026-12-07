"""Leiautes fiscais confirmados no PostgreSQL do Alterdata, sem escrever na origem."""
from psycopg2 import sql

FIELDS=('id','number','series','reference_date','issue_date','payment_date','supplier_code','supplier','supplier_tax_id','amount','net','iss','pis','cofins','csll','irrf','inss','cancelled','status','description','observation','source','source_table','source_type','number_end','party_key','access_key','access_key_state')
MONEY_FIELDS={'amount','net','iss','pis','cofins','csll','irrf','inss'}
DATE_FIELDS={'reference_date','issue_date','payment_date'}

def fiscal_union(cursor,company,*,direction='all'):
    """Tabelas individuais são derivadas apenas do código numérico já validado."""
    if direction not in ('all','incoming','outgoing'):raise ValueError('Tipo de nota inválido.')
    incoming=direction!='outgoing';outgoing=direction!='incoming'
    code=int(company);suffix=f'{code:05d}'
    names=(['isstomador'] if incoming else [])+['m'+suffix]+(['is'+suffix,'cl'+suffix] if outgoing else [])+['fornec']
    cursor.execute("SELECT table_name,column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=ANY(%s)",('wfiscal',names))
    catalog={}
    for table,column in cursor.fetchall():catalog.setdefault(table,set()).add(column)
    def require(table,columns):
        if not set(columns)<=catalog.get(table,set()):raise ValueError('O leiaute de wfiscal.'+table+' mudou ou não está acessível. A pesquisa completa foi interrompida para conferência.')
    require('fornec',['cdfornecedor','nmnome','cdcgc'])
    queries=[];params=[];available=[];unavailable=[];warnings=[]
    client='cl'+suffix;has_client=outgoing and client in catalog
    if has_client:require(client,['cdcliente','nmnome','cdcgc'])
    if outgoing and not has_client:warnings.append('Cadastro de clientes desta empresa indisponível: as saídas podem ser pesquisadas por número, mas seus nomes podem não estar disponíveis.')
    def col(table,name):return sql.SQL('n.{}').format(sql.Identifier(name)) if name in catalog[table] else sql.SQL('NULL')
    def participant(key):return sql.SQL('{} || COALESCE({}::text,\'\')').format(sql.Literal(key),key_expr)
    def append(table,label,values,joins,where=sql.SQL('TRUE'),scope=()):
        columns=[]
        values['source_table']=sql.Literal('wfiscal.'+table)
        if table.startswith('m') and 'chave_acesso_nota_eletronica' in catalog.get(table,set()):
            key=col(table,'chave_acesso_nota_eletronica')
            values['access_key']=key
            values['access_key_state']=sql.SQL("CASE WHEN {} IS NULL OR btrim({}::text)='' THEN 'not_registered' ELSE 'present' END").format(key,key)
        else:values['access_key_state']=sql.Literal('column_unavailable')
        for field in FIELDS:
            kind='double precision' if field in MONEY_FIELDS else 'timestamp' if field in DATE_FIELDS else 'text'
            expression=values.get(field,sql.SQL('NULL'))
            columns.append(sql.SQL('({})::{} AS {}').format(expression,sql.SQL(kind),sql.Identifier(field)))
        queries.append(sql.SQL('SELECT {} FROM {} n {} WHERE {}').format(sql.SQL(',').join(columns),sql.Identifier('wfiscal',table),joins,where));params.extend(scope);available.append(dict(table='wfiscal.'+table,label=label))
    table='isstomador';label='ISS, Receitas e Deduções · ISS Tomador'
    if incoming and table in catalog:
        require(table,['idisstomador','idempresa','numero','idfornecedor','data','valordocumento'])
        mapping=dict(id='idisstomador',number='numero',series='serie',reference_date='data',issue_date='data_emissao',payment_date='dtpagamento',supplier_code='idfornecedor',amount='valordocumento',net='valor_liquido',iss='issretido',pis='vrpisret',cofins='vrcofinsret',csll='vrcsret',irrf='vrirrf',inss='vrinssret',cancelled='stcancelada',status='cdsitdocumento',description='nmdiscrserv',observation='obs',source_type='tipo')
        values={k:col(table,v) for k,v in mapping.items()};key_expr=col(table,'idfornecedor')
        values.update(supplier=sql.SQL('f.nmnome'),supplier_tax_id=sql.SQL('f.cdcgc'),source=sql.Literal(label),party_key=participant('F:'))
        append(table,label,values,sql.SQL('LEFT JOIN wfiscal.fornec f ON f.cdfornecedor=n.idfornecedor'),sql.SQL('n.idempresa=%s'),(code,))
    elif incoming:unavailable.append(label+' (tabela não disponível)')
    table='m'+suffix;label='Notas Fiscais e Produtos'
    if table in catalog:
        require(table,['cdnota','sttipo','idcodforcli','nmnumero','dtescrituracao','vlcontabil'])
        mapping=dict(id='cdnota',number='nmnumero',series='nmserie',reference_date='dtescrituracao',issue_date='dtemissao',supplier_code='idcodforcli',amount='vlcontabil',cancelled='stcancelada',status='cdsitdocumento',observation='nmobservacao',source_type='sttipo')
        values={k:col(table,v) for k,v in mapping.items()}
        client_name=sql.SQL('c.nmnome') if has_client else sql.SQL('NULL')
        client_tax=sql.SQL('c.cdcgc') if has_client else sql.SQL('NULL')
        values.update(supplier=sql.SQL("CASE n.sttipo WHEN 'E' THEN f.nmnome WHEN 'S' THEN {} END").format(client_name),
            supplier_tax_id=sql.SQL("CASE n.sttipo WHEN 'E' THEN f.cdcgc WHEN 'S' THEN {} END").format(client_tax),
            source=sql.SQL("CASE n.sttipo WHEN 'E' THEN 'Notas Fiscais e Produtos · Entrada' WHEN 'S' THEN 'Notas Fiscais e Produtos · Saída' END"),
            party_key=sql.SQL("CASE n.sttipo WHEN 'E' THEN 'F:' WHEN 'S' THEN 'C:' END || COALESCE(n.idcodforcli::text,'')"))
        joins=sql.SQL("LEFT JOIN wfiscal.fornec f ON n.sttipo='E' AND f.cdfornecedor=n.idcodforcli")
        if has_client:joins+=sql.SQL(" LEFT JOIN {} c ON n.sttipo='S' AND c.cdcliente=n.idcodforcli").format(sql.Identifier('wfiscal',client))
        where=sql.SQL("n.sttipo IN ('E','S')" if direction=='all' else "n.sttipo='E'" if incoming else "n.sttipo='S'")
        append(table,label,values,joins,where)
    else:unavailable.append(label+' (tabela da empresa não disponível)')
    table='is'+suffix;label='ISS, Receitas e Deduções · Saída/Receitas'
    if outgoing and table in catalog:
        require(table,['cdautoinc','nmnumeroinicial','dtdata','vlvalor','idcodcli'])
        mapping=dict(id='cdautoinc',number='nmnumeroinicial',number_end='nmnumerofinal',series='nmserie',reference_date='dtdata',issue_date='data_emissao',payment_date='dtpagamento',supplier_code='idcodcli',amount='vlvalor',net='valor_liquido',iss='vrissretido',pis='vrpisretido',cofins='vrcofinsretido',csll='vrcsslretido',inss='vrinssretido',cancelled='stcancelada',status='cdsitdocumento',description='nmdiscrserv',observation='nmobservacao',source_type='tipo')
        values={k:col(table,v) for k,v in mapping.items()};key_expr=col(table,'idcodcli')
        values.update(supplier=sql.SQL('c.nmnome') if has_client else sql.SQL('NULL'),supplier_tax_id=sql.SQL('c.cdcgc') if has_client else sql.SQL('NULL'),source=sql.Literal(label),party_key=participant('C:'))
        joins=sql.SQL('LEFT JOIN {} c ON c.cdcliente=n.idcodcli').format(sql.Identifier('wfiscal',client)) if has_client else sql.SQL('')
        append(table,label,values,joins)
    elif outgoing:unavailable.append(label+' (tabela da empresa não disponível)')
    if not queries:raise ValueError('Nenhuma das fontes fiscais está disponível para esta empresa.')
    return sql.SQL(' UNION ALL ').join(queries),params,available,unavailable,warnings
