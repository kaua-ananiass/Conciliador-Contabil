"""Registro das ferramentas universais. Nenhum SQL do modelo chega direto ao cursor."""
import json
from .policy import Policy,identifier
from .database import session,fetch_page,value,execute_read
from .guard import compile_query
from . import exports

def table_query(catalog,schema,table,columns=None,filters=None,ordering=None):
    info=catalog.describe(schema,table);permitted={c['name'] for c in info['columns']}
    if columns in (None,'todas'):columns=[c['name'] for c in info['columns']]
    if not isinstance(columns,list) or not columns or len(columns)>500 or any(c not in permitted for c in columns):raise ValueError('Colunas inexistentes ou não autorizadas.')
    conditions=[]
    if filters is None:filters=[]
    if not isinstance(filters,list) or len(filters)>30:raise ValueError('Use até 30 filtros estruturados.')
    operators={'eq':'=','ne':'<>','gt':'>','gte':'>=','lt':'<','lte':'<=','like':'LIKE','ilike':'ILIKE'}
    for f in filters:
        if not isinstance(f,dict) or set(f)-{'coluna','operador','valor'} or f.get('coluna') not in permitted:raise ValueError('Filtro não autorizado.')
        column=catalog.name(f['coluna']);op=f.get('operador','eq');v=f.get('valor')
        if op in ('is_null','not_null'):expression=column+(' IS NULL' if op=='is_null' else ' IS NOT NULL')
        elif op=='in':
            if not isinstance(v,list) or not 1<=len(v)<=100:raise ValueError('Filtro IN exige lista de até 100 valores.')
            if any(isinstance(x,(dict,list)) for x in v):raise ValueError('Valor de filtro inválido.')
            expression=column+' IN ('+', '.join(catalog.literal(x) for x in v)+')'
        elif op in operators:
            if isinstance(v,(dict,list)) or v is None:raise ValueError('Use is_null para NULL e valores escalares nos demais filtros.')
            expression=column+' '+operators[op]+' '+catalog.literal(v)
        else:raise ValueError('Operador não autorizado.')
        conditions.append(expression)
    if ordering is None:ordering=[]
    if not isinstance(ordering,list) or len(ordering)>20:raise ValueError('Ordenação inválida.')
    order=[];ordered=[]
    for item in ordering:
        if not isinstance(item,dict) or set(item)-{'coluna','direcao'} or item.get('coluna') not in permitted or item.get('direcao','asc').lower() not in ('asc','desc'):raise ValueError('Ordenação inválida.')
        order.append(catalog.name(item['coluna'])+' '+item.get('direcao','asc').upper());ordered.append(item['coluna'])
    for key in info['primary_key']:
        if key not in ordered:order.append(catalog.name(key)+' ASC')
    # Sem PK, desempatar por todos os campos é determinístico para registros distintos.
    if not info['primary_key']:
        order.append('ROW('+', '.join(catalog.name(c['name'])+'::text' for c in info['columns'])+')::text ASC')
    query='SELECT '+', '.join(catalog.name(c) for c in columns)+' FROM '+catalog.name(schema,table)
    if conditions:query+=' WHERE '+' AND '.join('('+c+')' for c in conditions)
    # ROW é gerado pelo servidor após o parser do SQL do usuário; a chave é autorizada.
    statement,sources=compile_query(query,catalog)
    # Os aliases de qualify mantêm os nomes originais nas projeções.
    statement='SELECT * FROM ('+statement+') AS pagina_base'
    # Ordenação deve referenciar somente colunas projetadas. PK omitida fica no interior.
    if set(info['primary_key'])<=set(columns) and all(c in columns for c in ordered):
        if not info['primary_key'] and any(c['name'] not in columns for c in info['columns']):
            order=[catalog.name(c)+'::text ASC' for c in columns]
        statement+=' ORDER BY '+', '.join(order)
    else:
        # Compilar com todas as colunas e ordenar antes de projetar garante desempate.
        base,_=compile_query('SELECT * FROM '+catalog.name(schema,table)+(' WHERE '+' AND '.join(conditions) if conditions else ''),catalog)
        statement='SELECT '+', '.join(catalog.name(c) for c in columns)+' FROM ('+base+') AS pagina_base ORDER BY '+', '.join(order)
    return statement,sources,info

def register(mcp,tool,connector):
    @tool
    def listar_schemas(empresa:int)->dict:
        """Lista somente schemas autorizados com tabelas acessíveis à empresa. Não expõe catálogo administrativo."""
        with session(connector,empresa,'listar_schemas') as (_,catalog,_):
            return {'schemas':sorted({r['schema'] for r in catalog.tables()})}

    @tool
    def listar_tabelas(empresa:int,schema:str='',pagina:int=0,tamanho_pagina:int=100)->dict:
        """Descobre tabelas/views autorizadas da empresa. Schema opcional. Não exige filtros comerciais nem exercício."""
        with session(connector,empresa,'listar_tabelas') as (_,catalog,state):
            if type(pagina) is not int or pagina<0 or not 1<=tamanho_pagina<=1000:raise ValueError('Paginação inválida.')
            rows=catalog.tables(schema or None);start=pagina*tamanho_pagina;state['rows']=min(tamanho_pagina,max(0,len(rows)-start))
            return dict(tabelas=rows[start:start+tamanho_pagina],total=len(rows),pagina=pagina,ha_mais=len(rows)>start+tamanho_pagina)

    @tool
    def descrever_tabela(empresa:int,schema:str,tabela:str)->dict:
        """Colunas técnicas autorizadas, tipos, precisão, escala, NULL, defaults, comentários, PK e escopo. Campos ocultos não são expostos."""
        with session(connector,empresa,'descrever_tabela') as (_,catalog,_):return {k:v for k,v in catalog.describe(schema,tabela).items() if k!='escopo'}

    @tool
    def consultar_tabela(empresa:int,schema:str,tabela:str,colunas:list[str]|str='todas',filtros:list[dict]|None=None,ordenacao:list[dict]|None=None,pagina:int=0,tamanho_pagina:int=100,incluir_total:bool=False)->dict:
        """Retorna todas as colunas autorizadas ou uma projeção. Filtros opcionais: [{coluna,operador,valor}]; operadores eq,ne,gt,gte,lt,lte,like,ilike,in,is_null,not_null. Ordenação [{coluna,direcao:asc|desc}]. Sem período ou filtro comercial obrigatório. PK desempata; páginas separadas não são snapshot único: para isso use exportar_dados."""
        with session(connector,empresa,'consultar_tabela') as (con,catalog,state):
            statement,sources,info=table_query(catalog,schema,tabela,colunas,filtros,ordenacao)
            result=fetch_page(con,catalog,statement,sources,pagina,tamanho_pagina,incluir_total);state['rows']=len(result['registros'])
            result['chave_unica']=info['primary_key'];result['filtros']=filtros or [];result['ordenacao_solicitada']=ordenacao or [];return result

    @tool
    def consultar_registro(empresa:int,schema:str,tabela:str,identificador:dict)->dict:
        """Registro completo autorizado por chave primária, inclusive composta: identificador={coluna:valor}. Sem PK declarada, não presume unicidade."""
        with session(connector,empresa,'consultar_registro') as (con,catalog,state):
            info=catalog.describe(schema,tabela)
            if not isinstance(identificador,dict) or not info['primary_key'] or set(identificador)!=set(info['primary_key']):raise ValueError('Informe exatamente todas as colunas da chave primária declarada.')
            statement,sources,_=table_query(catalog,schema,tabela,filters=[dict(coluna=k,operador='eq',valor=v) for k,v in identificador.items()])
            result=fetch_page(con,catalog,statement,sources,0,2);state['rows']=len(result['registros'])
            if len(result['registros'])>1:raise ValueError('Chave retornou mais de um registro; integridade precisa de revisão.')
            return result

    @tool
    def contar_registros(empresa:int,schema:str,tabela:str,filtros:list[dict]|None=None)->dict:
        """Contagem exata no escopo autorizado, com filtros comerciais opcionais."""
        with session(connector,empresa,'contar_registros') as (con,catalog,_):
            statement,sources,_=table_query(catalog,schema,tabela,filters=filtros)
            with con.cursor() as cur:execute_read(cur,'SELECT count(*) FROM ('+statement+') AS n');total=cur.fetchone()[0]
            return dict(total=total,tabelas_consultadas=sources)

    @tool
    def executar_select(empresa:int,consulta:str,pagina:int=0,tamanho_pagina:int=100,incluir_total:bool=False)->dict:
        """SQL PostgreSQL dinâmico validado por AST: SELECT, CTE de leitura, JOIN, UNION, agregações, subconsultas e janelas nativas autorizadas. Toda origem deve usar schema.tabela e é reescrita para impor empresa/colunas. Sem comandos, funções externas, SQL de escrita ou catálogo administrativo. Use ORDER BY determinístico; exportação oferece snapshot integral único."""
        with session(connector,empresa,'executar_select',consulta) as (con,catalog,state):
            statement,sources=compile_query(consulta,catalog)
            if 'ORDER BY' not in statement.upper():
                # Desempate universal pela representação autorizada da linha; duplicatas idênticas são indistinguíveis.
                statement='SELECT * FROM ('+statement+') AS ordenado_mcp ORDER BY ROW(ordenado_mcp.*)::text'
            result=fetch_page(con,catalog,statement,sources,pagina,tamanho_pagina,incluir_total);state['rows']=len(result['registros']);return result

    @tool
    def exportar_dados(empresa:int,consulta:str,formato:str='csv')->dict:
        """Exporta SELECT autorizado completo em CSV, JSON ou Parquet, em único snapshot REPEATABLE READ. Sem filtros comerciais obrigatórios. Retorna URI MCP autenticada, manifesto, total de linhas, bytes, SHA-256 e expiração. Use ler_exportacao para recuperar blocos pelo próprio chat; não retorna caminho local inacessível. Excesso técnico falha sem publicar arquivo incompleto."""
        with session(connector,empresa,'exportar_dados',consulta) as (con,catalog,state):
            statement,sources=compile_query(consulta,catalog);result=exports.export(con,catalog,statement,sources,formato);state['rows']=result['linhas']
            return dict(arquivo=result,recuperacao='Leia a URI por resources/read do MCP ou use ler_exportacao(id,offset). Acesso pelo mesmo canal autenticado; expire automaticamente. Para análise sem baixar tudo, executar_select permite agregações sobre a origem.')

    @tool
    def ler_exportacao(id:str,offset:int=0,tamanho:int=12288)->dict:
        """Recupera arquivo exportado PELO CANAL MCP autenticado, em blocos base64 de até 12 KiB para evitar truncamento no chat. Continue proximo_offset até concluido=true e confira SHA-256 do arquivo recomposto. Verifica identidade, empresa, política atual e expiração. Para grandes arquivos, prefira resources/read por um cliente MCP compatível; agregações podem ser feitas com executar_select sem carregar o arquivo na conversa."""
        item=exports.metadata(id)
        from .database import audit
        result=exports.chunk(id,offset,tamanho);audit(item['empresa'],'ler_exportacao','sucesso',0)
        return result

    @mcp.resource('conciliador://exportacoes/{id}',mime_type='application/octet-stream')
    def arquivo_exportado(id:str)->bytes:
        item=exports.metadata(id)
        from .database import audit
        audit(item['empresa'],'resources/read','sucesso',item['linhas'])
        return exports.read_data(id)

    @tool
    def consultar_indices(empresa:int,schema:str,tabela:str)->dict:
        """Índices declarados da tabela autorizada, sem executar ANALYZE nem criar índices."""
        with session(connector,empresa,'consultar_indices') as (con,catalog,_):
            info=catalog.describe(schema,tabela);allowed={c['name'] for c in info['columns']}
            with con.cursor() as cur:
                cur.execute("""SELECT i.relname,ix.indisunique,ix.indisprimary,array_agg(a.attname ORDER BY a.attnum)
                    FROM pg_catalog.pg_index ix JOIN pg_catalog.pg_class t ON t.oid=ix.indrelid JOIN pg_catalog.pg_namespace n ON n.oid=t.relnamespace
                    JOIN pg_catalog.pg_class i ON i.oid=ix.indexrelid JOIN pg_catalog.pg_attribute a ON a.attrelid=t.oid AND a.attnum=ANY(ix.indkey)
                    WHERE n.nspname=%s AND t.relname=%s GROUP BY i.relname,ix.indisunique,ix.indisprimary ORDER BY i.relname""",(schema,tabela))
                rows=[dict(nome=n,unico=u,primario=p,colunas=cs) for n,u,p,cs in cur.fetchall() if set(cs)<=allowed]
            return dict(indices=rows,observacao='Índices de expressão e campos não autorizados são omitidos; nenhuma otimização é escrita no banco.')

    @tool
    def consultar_relacionamentos(empresa:int,schema:str,tabela:str)->dict:
        """Chaves estrangeiras declaradas com ambas as tabelas/colunas autorizadas. Vínculo configurado na política é separado e não é apresentado como FK real."""
        with session(connector,empresa,'consultar_relacionamentos') as (con,catalog,_):
            info=catalog.describe(schema,tabela);allowed={c['name'] for c in info['columns']};links=[]
            with con.cursor() as cur:
                cur.execute("""SELECT c.conname,ns.nspname,rt.relname,sa.attname,ta.attname
                    FROM pg_catalog.pg_constraint c JOIN pg_catalog.pg_class st ON st.oid=c.conrelid
                    JOIN pg_catalog.pg_namespace sn ON sn.oid=st.relnamespace JOIN pg_catalog.pg_class rt ON rt.oid=c.confrelid
                    JOIN pg_catalog.pg_namespace ns ON ns.oid=rt.relnamespace
                    JOIN LATERAL unnest(c.conkey,c.confkey) AS k(src,dst) ON TRUE
                    JOIN pg_catalog.pg_attribute sa ON sa.attrelid=st.oid AND sa.attnum=k.src
                    JOIN pg_catalog.pg_attribute ta ON ta.attrelid=rt.oid AND ta.attnum=k.dst
                    WHERE c.contype='f' AND sn.nspname=%s AND st.relname=%s ORDER BY c.conname,sa.attname""",(schema,tabela))
                rows=cur.fetchall()
            for name,s,t,source,target in rows:
                try:dest=catalog.describe(s,t)
                except ValueError:continue
                if source in allowed and target in {c['name'] for c in dest['columns']}:
                    links.append(dict(nome=name,coluna=source,destino=s+'.'+t,coluna_destino=target,tipo='FK declarada'))
            documented=[]
            for link in catalog.policy.data.get('relacionamentos_documentados',[]):
                origin=link['origem'].replace('{empresa}',f'{catalog.company:05d}');target=link['destino'].replace('{empresa}',f'{catalog.company:05d}')
                if schema+'.'+tabela not in (origin,target):continue
                try:
                    source_info=catalog.describe(*origin.split('.'));target_info=catalog.describe(*target.split('.'))
                except ValueError:continue
                if link['coluna'] in {c['name'] for c in source_info['columns']} and link['coluna_destino'] in {c['name'] for c in target_info['columns']}:
                    documented.append({**link,'origem':origin,'destino':target})
            return dict(declarados=links,documentados_ou_inferidos=documented,vinculo_configurado=info['escopo'].get('vinculo'),observacao='Vínculos da política são distintos de FKs. Descubra cabeçalho e itens antes de agregar para evitar multiplicar totais. Valide vínculos inferidos antes de usá-los como identidade.')

    @tool
    def consultar_dicionario(empresa:int,schema:str,tabela:str)->dict:
        """Comentários reais de campos autorizados e convenções conhecidas, explicitamente distintas de valores armazenados."""
        with session(connector,empresa,'consultar_dicionario') as (_,catalog,_):
            info=catalog.describe(schema,tabela)
            return dict(campos=[dict(nome=c['name'],tipo=c['data_type'],comentario_banco=c['comment']) for c in info['columns']],
                convencoes_conector={'mNNNNN':'Mercadorias: E entrada, S saída no leiaute validado; confirme sttipo da fonte.',
                'mvNNNNN':'Movimentos: negativo=débito no leiaute validado; não somar contrapartidas em duplicidade.',
                'valores':'Não suponha centavos na consulta universal: retém a unidade armazenada. Ferramentas legadas sinalizam _cents.',
                'observacao':'Sem comentário cadastrado, o significado do campo permanece não confirmado. IBS/CBS e campos novos são descobertos pelos metadados; não são inventados.'})

    @tool
    def listar_exercicios(empresa:int,schema:str,tabela:str,coluna_data:str)->dict:
        """Exercícios realmente presentes em coluna date/timestamp autorizada, sem exercício padrão. Inclui contagem de registros sem data."""
        with session(connector,empresa,'listar_exercicios') as (con,catalog,state):
            info=catalog.describe(schema,tabela);column=next((c for c in info['columns'] if c['name']==coluna_data),None)
            if not column or not (column['data_type']=='date' or column['data_type'].startswith('timestamp')):raise ValueError('Escolha uma coluna de data autorizada.')
            source=catalog.name(schema,tabela);field=catalog.name(coluna_data)
            query=f'SELECT EXTRACT(YEAR FROM {field}) AS exercicio,COUNT(*) AS registros,MIN({field}) AS primeira_data,MAX({field}) AS ultima_data FROM {source} GROUP BY EXTRACT(YEAR FROM {field}) ORDER BY exercicio'
            statement,sources=compile_query(query,catalog);result=fetch_page(con,catalog,statement,sources,0,1000);state['rows']=len(result['registros']);return result

    @tool
    def consultar_xml(empresa:int,schema:str,tabela:str,coluna_xml:str,identificador:dict)->dict:
        """Recupera XML armazenado em coluna autorizada e registro identificado por PK. Não acessa rede nem interpreta entidades XML externas. XML grande pode ser extraído por exportar_dados."""
        with session(connector,empresa,'consultar_xml') as (con,catalog,state):
            info=catalog.describe(schema,tabela)
            if coluna_xml not in {c['name'] for c in info['columns']}:raise ValueError('Informe uma coluna existente e autorizada que armazene o XML. O conteúdo é devolvido sem interpretação.')
            if not isinstance(identificador,dict) or not info['primary_key'] or set(identificador)!=set(info['primary_key']):raise ValueError('Informe a chave primária completa.')
            statement,sources,_=table_query(catalog,schema,tabela,[*info['primary_key'],coluna_xml],[dict(coluna=k,operador='eq',valor=v) for k,v in identificador.items()])
            result=fetch_page(con,catalog,statement,sources,0,1);state['rows']=len(result['registros']);return result

