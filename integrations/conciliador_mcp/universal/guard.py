"""Parser AST e reescrita de cada origem em projeção/escopo autorizados."""
import sqlglot
import logging
from sqlglot import exp
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope,Scope
logging.getLogger('sqlglot').disabled=True  # Erros são devolvidos sem registrar SQL/literais sensíveis.

# Somente funções nativas inofensivas, resolvidas com search_path=pg_catalog.
FUNCTIONS=set('count sum avg min max abs round floor ceil ceiling power sqrt mod coalesce nullif greatest least lower upper trim ltrim rtrim btrim length char_length octet_length substring substr left right replace translate concat concat_ws position strpos split_part regexp_replace regexp_match regexp_matches regexp_split_to_array to_char to_date to_timestamp date_trunc date_part extract age now current_date current_timestamp current_time localtimestamp row_number rank dense_rank percent_rank cume_dist ntile lag lead first_value last_value nth_value array_agg string_agg bool_and bool_or every json_agg jsonb_agg json_build_object jsonb_build_object json_object_agg jsonb_object_agg json_array_length jsonb_array_length json_extract_path_text jsonb_extract_path_text to_json to_jsonb encode decode convert_from convert_to unnest cardinality array_length array_to_string'.split())
FUNCTIONS.difference_update({'array_agg','string_agg','json_agg','jsonb_agg','json_object_agg','jsonb_object_agg'})  # Use streaming de exportação, não agregação de toda a tabela em um objeto.
NODES=set('Select Union Intersect Except Subquery With CTE Table TableAlias Identifier Column Star Alias Literal Null Boolean Paren Tuple Array Bracket Cast DataType DataTypeParam Neg Add Sub Mul Div Mod Pow EQ NEQ GT GTE LT LTE And Or Not Is In Between Like ILike Escape Where From Join Group Having Order Ordered Limit Offset Distinct Window WindowSpec Case If Exists Filter WithinGroup Interval Var Dot DPipe Collate'.split())
TYPES=set('TEXT VARCHAR CHAR NCHAR NVARCHAR BPCHAR INT BIGINT SMALLINT TINYINT UINT UBIGINT DECIMAL BIGDECIMAL DOUBLE FLOAT REAL BOOLEAN DATE DATETIME TIMESTAMP TIMESTAMPTZ TIMETZ TIME UUID JSON JSONB BYTEA BINARY VARBINARY ARRAY INTERVAL UNKNOWN NULL'.split())

def parse_query(query):
    if not isinstance(query,str) or not query.strip() or len(query)>50000:raise ValueError('Informe um SELECT de até 50 mil caracteres.')
    try:statements=sqlglot.parse(query,read='postgres')
    except Exception:raise ValueError('SQL PostgreSQL inválido ou não suportado pelo parser.') from None
    if len(statements)!=1 or not isinstance(statements[0],(exp.Select,exp.Union,exp.Intersect,exp.Except)):
        raise ValueError('Somente uma consulta SELECT é permitida, incluindo WITH de leitura.')
    tree=statements[0]
    for name in tree.find_all(exp.Identifier):
        if not name.args.get('quoted'):name.set('this',name.name.lower())
    if len(list(tree.walk()))>4000:raise ValueError('Consulta complexa demais; divida em etapas.')
    for node in tree.walk():
        if isinstance(node,exp.Func) and not isinstance(node,(exp.Cast,exp.Case,exp.If,exp.Array,exp.Exists)):
            name=node.name.lower() if isinstance(node,exp.Anonymous) else node.sql_name().lower()
            if name not in FUNCTIONS:raise ValueError('Função não autorizada: '+name)
        elif type(node).__name__ not in NODES:
            raise ValueError('Construção SQL não autorizada: '+type(node).__name__)
        if isinstance(node,exp.DataType) and (str(node.this.value).upper() not in TYPES or node.args.get('kind')):
            raise ValueError('Conversão para tipo não autorizado.')
        if isinstance(node,exp.With) and node.args.get('recursive'):raise ValueError('CTE recursiva não permitida por limite de recursos.')
        if isinstance(node,exp.Array) and (node.find(exp.Select) or node.find(exp.Union)):raise ValueError('Array de subconsulta sem limite de memória não permitido; use exportar_dados.')
        if isinstance(node,exp.Dot):raise ValueError('Funções qualificadas e operadores de extensão não são permitidos; use funções nativas autorizadas.')
        if isinstance(node,exp.Collate):raise ValueError('Collation personalizada não autorizada.')
        if isinstance(node,exp.Table) and (not isinstance(node.this,exp.Identifier) or node.catalog):raise ValueError('Origem SQL não autorizada.')
        if isinstance(node,exp.Identifier) and any(ord(c)<32 for c in node.name):raise ValueError('Identificador inválido.')
    return tree

def compile_query(query,catalog):
    tree=parse_query(query);schema={};sources=[]
    scopes=traverse_scope(tree)
    for scope in scopes:
        for _,(_,source) in scope.selected_sources.items():
            if isinstance(source,Scope):continue
            if not isinstance(source,exp.Table) or not source.db:raise ValueError('Use schema.tabela em toda origem física.')
            schema_name,table=source.db,source.name
            info=catalog.describe(schema_name,table)
            schema.setdefault(schema_name,{})[table]={c['name']:c['sql_type'] for c in info['columns']}
    if not schema:raise ValueError('A consulta deve referenciar ao menos uma tabela autorizada.')
    try:tree=qualify(tree,dialect='postgres',schema=schema,validate_qualify_columns=True)
    except Exception:raise ValueError('Coluna inexistente, ambígua ou não autorizada na consulta.') from None
    # Qualificação ocorre antes da blindagem: * e referências a campos ocultos não escapam.
    for scope in list(traverse_scope(tree)):
        for alias,(_,source) in list(scope.selected_sources.items()):
            if isinstance(source,Scope):continue
            if not isinstance(source,exp.Table):raise ValueError('Origem inválida.')
            info=catalog.describe(source.db,source.name)
            shield=catalog.shield_sql(source.db,source.name,info)
            replacement=sqlglot.parse_one(shield,read='postgres').subquery(alias=alias)
            source.replace(replacement);sources.append(source.db+'.'+source.name)
    names=tree.named_selects
    if not names or any(not n or n=='*' for n in names) or len(set(names))!=len(names):raise ValueError('Nomeie as colunas de saída com aliases únicos.')
    order=tree.args.get('order') or exp.Order(expressions=[])
    # CAST permite desempatar XML/JSON/arrays sem exigir operador de ordenação nativo.
    if isinstance(tree,exp.Select) and not tree.args.get('distinct'):
        ties=[exp.Ordered(this=exp.Cast(this=(s.this if isinstance(s,exp.Alias) else s).copy(),to=exp.DataType.build('TEXT'))) for s in tree.selects]
    elif isinstance(tree,exp.Select):ties=[exp.Ordered(this=exp.column(n,quoted=True)) for n in names]
    else:
        limit=tree.args.pop('limit',None);offset=tree.args.pop('offset',None);tree.args.pop('order',None)
        tree=exp.select('*').from_(tree.subquery('resultado_uniao'))
        if limit:tree.set('limit',limit)
        if offset:tree.set('offset',offset)
        ties=[exp.Ordered(this=exp.Cast(this=exp.column(n,quoted=True),to=exp.DataType.build('TEXT'))) for n in names]
    order.set('expressions',[*order.expressions,*ties]);tree.set('order',order)
    return tree.sql(dialect='postgres'),sorted(set(sources))
