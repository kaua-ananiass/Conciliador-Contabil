"""Consulta OAuth e sincronização transacional da carteira Lumen."""
import json,os,re,time,urllib.request,urllib.parse,urllib.error
from collections import Counter
from datetime import datetime
from sqlalchemy import select
from . import lumen_credentials as credentials
from .models import Company,LumenClient,LumenCompanyLink,LumenSync

def digits(value):return re.sub(r'\D','',str(value or ''))

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class Client:
    def __init__(self,config):
        self.config=config;self.token=None;self.expires=0;self.deadline=time.monotonic()+180;self.bytes_read=0
        self.opener=urllib.request.build_opener(NoRedirect())
    def request(self,url,data=None,token=None):
        for attempt in range(3):
            if time.monotonic()>=self.deadline:raise ValueError('A consulta Lumen excedeu o tempo máximo. Tente novamente.')
            headers={'Accept':'application/json'}
            if data is not None:headers['Content-Type']='application/x-www-form-urlencoded'
            if token:headers['Authorization']='Bearer '+token
            try:
                with self.opener.open(urllib.request.Request(url,data=data,headers=headers),timeout=min(30,max(1,self.deadline-time.monotonic()))) as response:
                    raw=response.read(10_000_001)
                    self.bytes_read+=len(raw)
                    if len(raw)>10_000_000 or self.bytes_read>25_000_000:raise ValueError('Resposta Lumen acima do limite permitido.')
                    try:return json.loads(raw)
                    except (ValueError,UnicodeError):raise ValueError('A Lumen retornou uma resposta JSON inválida.') from None
            except urllib.error.HTTPError as error:
                if error.code==401:raise
                if error.code in (429,500,502,503,504) and attempt<2:
                    retry=error.headers.get('Retry-After','')
                    delay=min(10,float(retry)) if retry.isdigit() else 2**attempt
                    time.sleep(delay);continue
                raise ValueError(f'A Lumen não concluiu a consulta (HTTP {error.code}).') from None
            except (urllib.error.URLError,TimeoutError,OSError):
                if attempt<2:time.sleep(2**attempt);continue
                raise ValueError('Não foi possível conectar à Lumen. Confira a conexão e tente novamente.') from None
    def access_token(self):
        if self.token and time.monotonic()<self.expires-60:return self.token
        config=self.config
        body=urllib.parse.urlencode(dict(client_id=config['client_id'],client_secret=config['client_secret'],scope=config['scope'],grant_type='client_credentials')).encode()
        try:reply=self.request('https://login.microsoftonline.com/'+config['tenant_id']+'/oauth2/v2.0/token',body)
        except urllib.error.HTTPError:raise ValueError('A autenticação Lumen foi recusada. Confira as credenciais OAuth.') from None
        if not isinstance(reply,dict) or not isinstance(reply.get('access_token'),str):raise ValueError('A autenticação não retornou um token válido.')
        self.token=reply['access_token'];self.expires=time.monotonic()+int(reply.get('expires_in',3599));return self.token
    def page(self,number):
        url=self.config['base_url']+'/clients?'+urllib.parse.urlencode(dict(page=number,pageSize=self.config['page_size']))
        for attempt in range(2):
            try:return self.request(url,token=self.access_token())
            except urllib.error.HTTPError:
                self.token=None
                if attempt:raise ValueError('A Lumen recusou o acesso mesmo após renovar o token.') from None
    def all_clients(self):
        rows=[];seen=set();expected=None;pages=None
        for number in range(1,201):
            reply=self.page(number)
            if not isinstance(reply,dict) or not isinstance(reply.get('data'),list) or not isinstance(reply.get('pagination'),dict):raise ValueError('A estrutura de clientes da Lumen mudou. Sincronização cancelada.')
            meta=reply['pagination'];total=meta.get('total');count=meta.get('totalPages')
            if type(total) is not int or type(count) is not int or total<0 or total>10000 or count<0 or count>200 or meta.get('page')!=number:
                raise ValueError('Paginação Lumen inválida ou acima do limite de segurança.')
            if expected is not None and (expected!=total or pages!=count):raise ValueError('O catálogo mudou durante a leitura. Tente sincronizar novamente.')
            expected=total;pages=count
            for item in reply['data']:
                if not isinstance(item,dict) or not str(item.get('clientId','')).isdigit():raise ValueError('Cliente Lumen sem identificador válido.')
                identifier=str(item['clientId'])
                if identifier in seen:raise ValueError('A Lumen repetiu clientes entre páginas. Sincronização cancelada.')
                seen.add(identifier);rows.append(item)
            if number>=max(1,pages):
                if len(rows)!=expected:raise ValueError('A leitura Lumen ficou incompleta. O catálogo anterior foi preservado.')
                return rows,number
        raise ValueError('Limite de páginas atingido.')

def normalized(item):
    for key in ('legalName','displayName','tradeName','taxId','registrationType','email','phone','status','startedAt'):
        if item.get(key) is not None and not isinstance(item[key],str):raise ValueError('Um campo cadastral Lumen mudou de formato. Sincronização cancelada.')
    name=str(item.get('legalName') or item.get('displayName') or item.get('tradeName') or '').strip()
    if not name:raise ValueError('A Lumen retornou um cliente sem nome. Sincronização cancelada.')
    address=item.get('address') or {}
    if not isinstance(address,dict):raise ValueError('Endereço de cliente em formato inesperado.')
    return dict(legal_name=name,trade_name=str(item.get('tradeName') or ''),display_name=str(item.get('displayName') or ''),tax_id=digits(item.get('taxId')),registration_type=str(item.get('registrationType') or ''),email=str(item.get('email') or ''),phone=str(item.get('phone') or ''),address_json=json.dumps({key:address.get(key) for key in ('country','state','city','postalCode','district','street','number','complement')},ensure_ascii=False),source_status=str(item.get('status') or ''),started_at=str(item.get('startedAt') or ''))

def rematch(session,key):
    clients=list(session.scalars(select(LumenClient).where(LumenClient.source_key==key)))
    companies=list(session.scalars(select(Company).where(Company.active==True,Company.external_code!='')))
    remote=Counter(c.tax_id for c in clients if c.tax_id);local=Counter(digits(c.tax_id) for c in companies if digits(c.tax_id))
    existing=list(session.scalars(select(LumenCompanyLink).where(LumenCompanyLink.source_key==key)))
    by_company={link.company_id:link for link in existing}
    by_tax={c.tax_id:c for c in clients if c.tax_id and remote[c.tax_id]==1}
    for link in existing:
        company=next((c for c in companies if c.id==link.company_id),None)
        client=next((c for c in clients if c.id==link.client_id),None)
        if link.manual:
            if not link.ignored and (not company or not client or not client.tax_id or digits(company.tax_id)!=client.tax_id):
                session.delete(link);by_company.pop(link.company_id,None)
            continue
        if not company or not client or digits(company.tax_id)!=client.tax_id or remote[client.tax_id]!=1 or local[client.tax_id]!=1:
            session.delete(link);by_company.pop(link.company_id,None)
    session.flush()
    for company in companies:
        tax=digits(company.tax_id)
        if len(tax) in (11,14) and local[tax]==1 and tax in by_tax and company.id not in by_company:
            session.add(LumenCompanyLink(source_key=key,company_id=company.id,client_id=by_tax[tax].id,manual=False))

def synchronize(service,client_factory=Client):
    config=credentials.load(service.db.directory,True)
    if not config:raise ValueError('Configure a integração Lumen antes de sincronizar.')
    key=config['source_key'];lock=service.db.directory/'lumen_sync.lock'
    try:
        descriptor=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:
        if time.time()-lock.stat().st_mtime>600:
            lock.unlink();return synchronize(service,client_factory)
        raise ValueError('Já existe uma sincronização Lumen em andamento.') from None
    os.close(descriptor)
    run_id=None
    try:
        with service.db.Session.begin() as session:
            run=LumenSync(source_key=key,status='running',started_at=datetime.now());session.add(run);session.flush();run_id=run.id
        rows,pages=client_factory(config).all_clients()
        prepared=[(str(item['clientId']),normalized(item)) for item in rows]
        with service.db.Session.begin() as session:
            cached={row.external_id:row for row in session.scalars(select(LumenClient).where(LumenClient.source_key==key))}
            for row in cached.values():row.missing=True
            for identifier,values in prepared:
                row=cached.get(identifier)
                if row is None:row=LumenClient(source_key=key,external_id=identifier);session.add(row)
                for field,value in values.items():setattr(row,field,value)
                row.missing=False;row.last_seen_at=datetime.now()
            session.flush();rematch(session,key)
            run=session.get(LumenSync,run_id);run.status='completed';run.finished_at=datetime.now();run.pages=pages;run.records=len(rows)
        return status(service)
    except Exception as error:
        if run_id:
            with service.db.Session.begin() as session:
                run=session.get(LumenSync,run_id);run.status='failed';run.finished_at=datetime.now();run.error='A sincronização não foi concluída. O catálogo anterior foi preservado.'
        if isinstance(error,ValueError):raise
        raise ValueError('Não foi possível concluir a sincronização Lumen. O catálogo anterior foi preservado.') from None
    finally:lock.unlink(missing_ok=True)

def status(service):
    config=credentials.load(service.db.directory)
    if not config:return dict(configured=False,clients=[],wallet_company_ids=[],last_sync=None)
    key=config['source_key']
    with service.db.Session() as session:
        rematch(session,key);session.commit()
        rows=list(session.scalars(select(LumenClient).where(LumenClient.source_key==key).order_by(LumenClient.legal_name)))
        links=list(session.scalars(select(LumenCompanyLink).where(LumenCompanyLink.source_key==key)))
        companies=list(session.scalars(select(Company).where(Company.active==True,Company.external_code!='')))
        last=session.scalar(select(LumenSync).where(LumenSync.source_key==key).order_by(LumenSync.id.desc()))
        linked={link.company_id for link in links if not link.ignored and any(row.id==link.client_id and row.source_status.lower()=='active' for row in rows)}
        result=[]
        for row in rows:
            candidates=[dict(id=c.id,name=c.name,external_code=c.external_code) for c in companies if row.tax_id and digits(c.tax_id)==row.tax_id]
            result.append(dict(id=row.id,external_id=row.external_id,name=row.legal_name,trade_name=row.trade_name,tax_id=row.tax_id,registration_type=row.registration_type,status=row.source_status,missing=row.missing,company_ids=[link.company_id for link in links if link.client_id==row.id and not link.ignored],candidates=candidates))
        return dict(configured=True,config=config,clients=result,wallet_company_ids=sorted(linked),last_sync=dict(status=last.status,finished_at=last.finished_at,records=last.records,pages=last.pages,error=last.error) if last else None)

def link(service,client_id,company_id,remove=False):
    config=credentials.load(service.db.directory)
    if not config:raise ValueError('Configure a integração Lumen.')
    with service.db.Session.begin() as session:
        client=session.get(LumenClient,int(client_id));company=session.get(Company,int(company_id))
        if not client or client.source_key!=config['source_key'] or not company or not company.active or not company.external_code:raise ValueError('Cliente ou empresa contábil indisponível.')
        if not client.tax_id or client.tax_id!=digits(company.tax_id):raise ValueError('O CPF/CNPJ do cliente precisa corresponder ao da empresa contábil.')
        row=session.scalar(select(LumenCompanyLink).where(LumenCompanyLink.source_key==config['source_key'],LumenCompanyLink.company_id==company.id))
        if remove:
            if row and row.client_id==client.id:row.manual=True;row.ignored=True
        elif row and row.client_id!=client.id and not row.ignored:raise ValueError('Esta empresa já está vinculada a outro cliente Lumen.')
        elif row:row.manual=True;row.ignored=False;row.client_id=client.id
        else:session.add(LumenCompanyLink(source_key=config['source_key'],company_id=company.id,client_id=client.id,manual=True))
    return status(service)
