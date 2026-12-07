"""Gera SQL revisável para o DBA; NUNCA executa CREATE/GRANT/ALTER no banco."""
import argparse
import os
from pathlib import Path
import re
from psycopg2 import sql
from credenciais import carregar
from universal.policy import Policy

def generate(connection,policy,user='conciliador_mcp_chat'):
    if not re.fullmatch(r'conciliador_mcp_[a-z0-9_]{1,40}',user):raise ValueError('Use um nome novo com prefixo conciliador_mcp_. Não use um usuário operacional existente.')
    with connection.cursor() as cur:
        cur.execute('SELECT current_database(),current_user');database,current=cur.fetchone()
    if user==current:raise ValueError('O destino não pode ser o usuário utilizado para gerar este arquivo.')
    quote=lambda name:sql.Identifier(name).as_string(connection)
    literal=lambda val:sql.Literal(val).as_string(connection)
    role=quote(user)
    statements=[
        '-- GERADO SOMENTE POR LEITURA. Revisar e executar como DBA no banco indicado.',
        '-- Cria um principal NOVO; não altera nem revoga acessos dos usuários operacionais.',
        '-- Ao terminar, defina a senha localmente no pgAdmin (não a grave neste arquivo).',
        '-- Política SHA-256: '+policy.digest,
        'BEGIN;',
        f'CREATE ROLE {role} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;',
        f'GRANT CONNECT ON DATABASE {quote(database)} TO {role};',
        f"ALTER ROLE {role} SET default_transaction_read_only = on;",
        f"ALTER ROLE {role} SET statement_timeout = '15s';",
        f"ALTER ROLE {role} SET lock_timeout = '3s';",
        f"ALTER ROLE {role} SET work_mem = '8MB';",
        f"ALTER ROLE {role} SET temp_file_limit = '128MB';",
        f"ALTER ROLE {role} SET search_path = pg_catalog;",
    ]
    for schema in policy.schemas:statements.append(f'GRANT USAGE ON SCHEMA {quote(schema)} TO {role};')
    allowed=policy.data['empresas'];sample=42 if allowed=='todas' else (allowed[0] if allowed else None)
    if sample is None:raise ValueError('Autorize ao menos uma empresa na política.')
    tables={}
    with connection.cursor(name='metadata_grants') as cur:
        cur.itersize=500
        cur.execute("SELECT table_schema,table_name,column_name,data_type FROM information_schema.columns WHERE table_schema=ANY(%s) ORDER BY table_schema,table_name,ordinal_position",(policy.schemas,))
        for schema,table,column,data_type in cur:
            match=re.search(r'([0-9]{5})$',table);company=int(match.group(1)) if match else sample
            try:
                if data_type=='USER-DEFINED':continue
                cols=policy.columns(schema,table,company,[{'name':column}])
            except ValueError:continue
            if cols:tables.setdefault((schema,table),[]).append(column)
    for (schema,table),columns in tables.items():
        statements.append(f'GRANT SELECT ({", ".join(quote(c) for c in columns)}) ON TABLE {quote(schema)}.{quote(table)} TO {role};')
    statements.extend(['COMMIT;','-- Defina a senha no pgAdmin e configure esse usuário no Conciliador MCP.',
        '-- Compartilhadas são filtradas por empresa/plano no servidor. Use views/RLS ou réplica quando precisar impor escopo também fora do MCP.',
        '-- Colunas e tabelas novas exigem nova revisão de grants; não há GRANT indiscriminado de futuros campos.'])
    return '\n'.join(statements)+'\n',len(tables)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--usuario',default='conciliador_mcp_chat')
    parser.add_argument('--saida',default='permissoes-leitura.sql')
    args=parser.parse_args()
    if not os.environ.get('ADEN_DB_PASSWORD'):
        saved=carregar()
        if not saved:raise ValueError('Configure a conexão local antes de gerar o script para o DBA.')
        for key,name in [('host','ADEN_DB_HOST'),('port','ADEN_DB_PORT'),('dbname','ADEN_DB_NAME'),('user','ADEN_DB_USER'),('password','ADEN_DB_PASSWORD')]:os.environ[name]=saved[key]
    from servidor import connect
    connection=connect()
    try:script,total=generate(connection,Policy(),args.usuario)
    finally:connection.rollback();connection.close()
    path=Path(args.saida).resolve();path.write_text(script,encoding='utf-8')
    print(f'SQL gerado para revisão: {path} ({total} tabelas autorizadas). Nenhuma permissão foi alterada no banco.')

if __name__=='__main__':main()
