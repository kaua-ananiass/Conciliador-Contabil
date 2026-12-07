import hashlib
import json
import os
from pathlib import Path
import re
import sys

SENSITIVE = re.compile(r'password|passwd|senha|secret|token|credential|credencial|private.?key|api.?key|access.?token|refresh.?token|connection.?string|(^|_)dsn($|_)',re.I)
ADMIN_TABLE = re.compile(r'config|parametr|usuario|usuari|login|oauth|auth|sessao|session|credencia|password|senha|token',re.I)
IDENTIFIER = re.compile(r'^[a-z_][a-z0-9_]{0,62}$')
DEFAULT = {
    'versao':1,'empresas':'todas','exigir_usuario_leitura':False,
    'schemas':['wfiscal','wcont','wphd'],
    'prefixos_empresa':{'wfiscal':['m','is','cl','di','cd','iv'],'wcont':['mv','sd','cc','sc']},
    'tabelas':{
        'wphd.empresa':{'empresa_coluna':'cdempresa'},
        'wfiscal.isstomador':{'empresa_coluna':'idempresa'},
        'wcont.empcont':{'empresa_coluna':'idempresa'},
        'wcont.contas':{'plano_coluna':'idplanodecontas'},
        'wcont.pcont':{'plano_coluna':'idplanodecontas'},
        'wfiscal.fornec':{'participantes_entrada':True},
        'wfiscal.item_detalhe':{'empresa_coluna':'empresa_cdempresa'},
        'wfiscal.item_movimento_reforma_tributaria':{'empresa_coluna':'empresa_cdempresa'},
        'wfiscal.produto_reforma_tributaria':{'empresa_coluna':'empresa_cdempresa'},
    },
    'relacionamentos_documentados':[
        {'origem':'wfiscal.di{empresa}','coluna':'idnota','destino':'wfiscal.m{empresa}','coluna_destino':'cdnota',
         'tipo':'Vínculo de leiaute, não FK','validacao':'Estrutura e um item da NF 901/empresa 42 conferidos em 02/12/2026. Não prova integridade de toda a base.'},
        {'origem':'wfiscal.item_detalhe','coluna':'di_iddipi','destino':'wfiscal.di{empresa}','coluna_destino':'iddipi',
         'tipo':'Vínculo inferido por metadados; validar correspondência e empresa antes de agregar'},
        {'origem':'wfiscal.item_movimento_reforma_tributaria','coluna':'di_iddipi','destino':'wfiscal.di{empresa}','coluna_destino':'iddipi',
         'tipo':'Vínculo inferido por metadados; validar correspondência e empresa antes de agregar'},
    ],
    'limites':{'pagina':1000,'resposta_bytes':1000000,'exportacao_bytes':25000000,
        'exportacao_linhas':500000,'exportacao_segundos':90,'expira_segundos':1800,'concorrencia':2},
}

def config_path():
    base=Path(sys.executable).parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
    return Path(os.environ.get('ADEN_MCP_POLICY',base/'politica-mcp.json'))

def identifier(value):
    if not isinstance(value,str) or not value or len(value.encode('utf-8'))>63 or any(ord(c)<32 for c in value):raise ValueError('Identificador técnico inválido.')
    return value

class Policy:
    def __init__(self,data=None):
        if data is None:
            path=config_path();data=json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else DEFAULT
        if not isinstance(data,dict) or data.get('versao')!=1:raise ValueError('Política MCP inválida.')
        self.data=data
        self.digest=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
        for schema in self.schemas:identifier(schema)
        if any(schema.startswith('pg_') or schema=='information_schema' or SENSITIVE.search(schema) for schema in self.schemas):raise ValueError('Catálogos de sistema e schemas sensíveis não são autorizáveis.')
        if type(data.get('exigir_usuario_leitura')) is not bool:raise ValueError('exigir_usuario_leitura deve ser true (principal dedicado) ou false (sessão de leitura controlada).')

    @property
    def require_readonly_role(self):return self.data['exigir_usuario_leitura']

    @property
    def access_mode(self):return 'principal_dedicado' if self.require_readonly_role else 'sessao_leitura_controlada'

    @property
    def schemas(self):return self.data.get('schemas',[])

    def company(self,company):
        if isinstance(company,bool) or not re.fullmatch(r'[0-9]{1,5}',str(company)) or not 1<=int(company)<=99999:raise ValueError('Código de empresa inválido.')
        allowed=self.data.get('empresas',[])
        if allowed!='todas' and int(company) not in allowed:raise ValueError('Empresa não autorizada pela política do servidor.')
        return int(company)

    def rule(self,schema,table,company):
        company=self.company(company);identifier(schema);identifier(table)
        if schema not in self.schemas or SENSITIVE.search(table) or ADMIN_TABLE.search(table):raise ValueError('Tabela não autorizada.')
        explicit=self.data.get('tabelas',{}).get(schema+'.'+table)
        if explicit is not None:
            if not isinstance(explicit,dict) or explicit.get('autorizada',True) is not True:raise ValueError('Tabela não autorizada.')
            if explicit.get('tabela_empresa') and not any(table==p+f'{company:05d}' for p in self.data.get('prefixos_empresa',{}).get(schema,[])):raise ValueError('Tabela específica de outra empresa não autorizada.')
            if not any(explicit.get(k) for k in ('tabela_empresa','empresa_coluna','plano_coluna','participantes_entrada','global','vinculo')):
                raise ValueError('Tabela sem escopo de autorização configurado.')
            return explicit
        for prefix in self.data.get('prefixos_empresa',{}).get(schema,[]):
            identifier(prefix)
            if table==prefix+f'{company:05d}':return {'tabela_empresa':True}
        raise ValueError('Tabela não autorizada para esta empresa. O administrador pode cadastrá-la na política, sem alterar o código.')

    def columns(self,schema,table,company,columns):
        rule=self.rule(schema,table,company)
        allow=rule.get('colunas','todas');deny=set(rule.get('colunas_negadas',[]))
        result=[c for c in columns if not SENSITIVE.search(c['name']) and c['name'] not in deny and (allow=='todas' or c['name'] in allow)]
        if not result:raise ValueError('Nenhuma coluna autorizada nessa tabela.')
        return result

    def limit(self,name,default,maximum):
        value=self.data.get('limites',{}).get(name,default)
        if type(value) is not int or not 1<=value<=maximum:raise ValueError('Limite técnico inválido na política: '+name)
        return value
