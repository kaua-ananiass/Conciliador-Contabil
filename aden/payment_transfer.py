"""Portable local payments. No credentials, connections or executable content."""
import hashlib
import json
import os
import re
import uuid
from datetime import date, datetime
from pathlib import Path
from sqlalchemy import select
from .models import Company, Plan, Workbook, Account, Bank, Supplier, Alias, Installment, Entry

MODELS={'companies':Company,'plans':Plan,'workbooks':Workbook,'accounts':Account,'banks':Bank,
        'suppliers':Supplier,'installments':Installment,'entries':Entry}
FIELDS={
 'companies':'id name trade_name tax_id external_code active',
 'plans':'id company_id name external_id',
 'workbooks':'id company_id plan_id name period mode',
 'accounts':'id company_id plan_id code classification description nature kind active verified external_id cost_center',
 'banks':'id company_id plan_id name bank agency number credit active notes',
 'suppliers':'id company_id name original_name tax_id active',
 'installments':'id company_id plan_id record_key document supplier_name issue_date invoice_cents number total amount_cents paid_date notes raw_json edited active',
 'entries':'id company_id plan_id workbook_id period payment_date supplier_id supplier_name description history document amount_cents bank_name debit credit installment_id operation group_id formulas_json reviewed internal_comment revision',
}
LIMIT=100*1024*1024
MAX_ROWS=100000


def selected_rows(service,p):
    from .desktop_api import scope
    company,plan,_=scope(service,p)
    mode=p.get('range')
    if mode not in ('month','year','all'):raise ValueError('Escolha mês, ano ou todos os lançamentos.')
    period=str(p.get('period') or '')
    if mode=='month' and not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',period):raise ValueError('Informe o mês no formato AAAA-MM.')
    if mode=='year' and not re.fullmatch(r'\d{4}',period):raise ValueError('Informe o ano com quatro dígitos.')
    rows=[row for row in service.entries(company) if row.plan_id==plan and (mode=='all' or mode=='month' and row.period==period or mode=='year' and row.period.startswith(period+'-'))]
    if not rows:raise ValueError('Não há lançamentos no período escolhido.')
    return rows


def export_excel_selection(service,p):
    from .excel_io import write_ledger
    from .models import ImportBatch
    rows=selected_rows(service,p);path=Path(p['path']).resolve()
    if path.suffix.lower()!='.xlsx':raise ValueError('Use a extensão .xlsx.')
    if service.db.directory in path.parents:raise ValueError('Salve fora da pasta interna de dados.')
    with service.db.Session() as session:
        originals={Path(batch.source_path).resolve() for batch in session.scalars(select(ImportBatch))}
    if path in originals:raise ValueError('Escolha outro nome para preservar a planilha original.')
    issues=service.validate(int(p['company']),rows)
    if issues and p.get('allow_pending') is not True:raise ValueError(f'{len(issues)} lançamento(s) com pendências. Autorize a exportação com pendências para continuar.')
    write_ledger(path,rows)
    path.with_suffix('.conferencia.json').write_text(json.dumps(dict(company_id=int(p['company']),periods=sorted({row.period for row in rows}),rows=len(rows),pending=issues,authorized_pending=p.get('allow_pending') is True),ensure_ascii=False,indent=2),encoding='utf-8')
    return dict(path=str(path),rows=len(rows))


def serialize(row, name):
    return {key:(getattr(row,key).isoformat() if isinstance(getattr(row,key),(date,datetime)) else getattr(row,key)) for key in FIELDS[name].split()}


def export_payment(service,p):
    from .desktop_api import scope,payment_rows
    company,plan,_=scope(service,p)
    if p.get('range'):
        initial=selected_rows(service,p);anchor=initial[0]
    else:anchor,initial=payment_rows(service,company,p['id'])
    if anchor.plan_id!=plan:raise ValueError('Pagamento de outro plano.')
    with service.db.Session() as session:
        rows={};pending=[row.id for row in initial]
        while pending:
            identifier=int(pending.pop())
            if identifier in rows:continue
            row=session.get(Entry,identifier)
            if not row or row.deleted:raise ValueError('Um pagamento vinculado não está disponível.')
            rows[row.id]=row
            if len(rows)>MAX_ROWS:raise ValueError('O conjunto excede 100 mil partidas. Exporte um período menor.')
            if row.group_id:
                pending.extend(session.scalars(select(Entry.id).where(Entry.company_id==row.company_id,Entry.group_id==row.group_id,Entry.deleted==False)))
            meta=json.loads(row.formulas_json or '{}')
            if meta.get('intercompany_source'):pending.append(meta['intercompany_source'])
            pending.extend((meta.get('intercompany_link') or {}).get('rows',{}))
        plans={row.plan_id for row in rows.values()};companies={row.company_id for row in rows.values()}
        books={row.workbook_id for row in rows.values() if row.workbook_id}
        suppliers={row.supplier_id for row in rows.values() if row.supplier_id}
        installments={row.installment_id for row in rows.values() if row.installment_id}
        # Include the complete schedule of each linked invoice, not unrelated payments.
        for identifier in list(installments):
            ins=session.get(Installment,identifier)
            installments.update(session.scalars(select(Installment.id).where(Installment.company_id==ins.company_id,Installment.plan_id==ins.plan_id,Installment.document==ins.document,Installment.supplier_name==ins.supplier_name,Installment.issue_date==ins.issue_date)))
        objects={'companies':[session.get(Company,i) for i in sorted(companies)],'plans':[session.get(Plan,i) for i in sorted(plans)],
                 'workbooks':[session.get(Workbook,i) for i in sorted(books)],
                 'accounts':list(session.scalars(select(Account).where(Account.plan_id.in_(plans)).order_by(Account.id))),
                 'banks':list(session.scalars(select(Bank).where(Bank.plan_id.in_(plans),Bank.name.in_({row.bank_name for row in rows.values()})))),
                 'suppliers':[session.get(Supplier,i) for i in sorted(suppliers)],
                 'installments':[session.get(Installment,i) for i in sorted(installments)],'entries':[rows[i] for i in sorted(rows)]}
        roots=[]
        for row in initial:
            meta=json.loads(row.formulas_json or '{}')
            if meta.get('payment_v1') and not meta.get('payment_root'):continue
            if meta.get('split_role') and meta.get('split_role')!='total':continue
            roots.append(row.id)
        package={'format':'conciliador-payment','version':2,'roots':roots or [anchor.id],'package_id':str(uuid.uuid4()),'created_at':datetime.now().isoformat(),
                 'root':anchor.id,'data':{name:[serialize(row,name) for row in values] for name,values in objects.items()}}
    raw=json.dumps(package,ensure_ascii=False,indent=2).encode('utf-8')
    if len(raw)>LIMIT:raise ValueError('O arquivo excede o limite de 100 MB. Exporte um período menor.')
    path=Path(p['path']).resolve()
    if path.suffix.lower()!='.conciliador':raise ValueError('Use a extensão .conciliador.')
    if path==service.db.path or service.db.directory in path.parents:raise ValueError('Salve o arquivo fora da pasta interna de dados.')
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        temp.write_bytes(raw);os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()
    return {'path':str(path),'parts':len(rows),'companies':len(companies),'payments':len(package['roots'])}


def read_package(path):
    path=Path(path)
    with path.open('rb') as stream:raw=stream.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('O arquivo excede o limite de 100 MB.')
    try:
        package=json.loads(raw.decode('utf-8-sig'))
        if package.get('format')!='conciliador-payment' or package.get('version') not in (1,2):raise ValueError()
        uuid.UUID(package['package_id']);data=package['data']
        if set(data)!=set(MODELS):raise ValueError()
        for name,records in data.items():
            if not isinstance(records,list) or len(records)>MAX_ROWS:raise ValueError()
            ids=set()
            for row in records:
                if not isinstance(row,dict) or set(row)!=set(FIELDS[name].split()):raise ValueError()
                if type(row['id']) is not int or row['id']<=0 or row['id'] in ids:raise ValueError()
                ids.add(row['id'])
                for value in row.values():
                    if value is not None and type(value) not in (str,int,bool):raise ValueError()
                    if isinstance(value,str) and len(value)>1000000:raise ValueError()
        indexes={name:{row['id']:row for row in records} for name,records in data.items()}
        if not 1<=len(data['entries'])<=MAX_ROWS or package['root'] not in indexes['entries']:raise ValueError()
        roots=package.get('roots',[package['root']])
        if not isinstance(roots,list) or not roots or any(type(i) is not int or i not in indexes['entries'] for i in roots) or len(roots)!=len(set(roots)):raise ValueError()
        for name,records in data.items():
            for row in records:
                for field,target in (('company_id','companies'),('plan_id','plans'),('workbook_id','workbooks'),('supplier_id','suppliers'),('installment_id','installments')):
                    if row.get(field) is not None and row[field] not in indexes[target]:raise ValueError()
                if row.get('plan_id') and indexes['plans'][row['plan_id']]['company_id']!=row['company_id']:raise ValueError()
                if row.get('workbook_id'):
                    book=indexes['workbooks'][row['workbook_id']]
                    if (book['company_id'],book['plan_id'])!=(row['company_id'],row['plan_id']):raise ValueError()
                if row.get('period') and not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',row['period']):raise ValueError()
        for row in data['entries']:
            if type(row['amount_cents']) is not int or abs(row['amount_cents'])>10**15:raise ValueError()
            meta=json.loads(row['formulas_json'] or '{}')
            if not isinstance(meta,dict):raise ValueError()
            source=meta.get('intercompany_source')
            if source and source not in indexes['entries']:raise ValueError()
            for identifier in (meta.get('intercompany_link') or {}).get('rows',{}):
                if int(identifier) not in indexes['entries']:raise ValueError()
    except (KeyError,TypeError,ValueError,AttributeError,RecursionError) as error:
        raise ValueError('Arquivo de lançamento inválido ou incompatível.') from error
    return package,hashlib.sha256(raw).hexdigest()


def preview_payment(service,p):
    package,digest=read_package(p['path']);data=package['data'];root=next(row for row in data['entries'] if row['id']==package['root'])
    meta=json.loads(root['formulas_json'] or '{}')
    return dict(digest=digest,companies=[c['name'] for c in data['companies']],supplier=root['supplier_name'],document=meta.get('payment_document',root['document']),
                period=root['period'],periods=sorted({row['period'] for row in data['entries']}),payments=len(package.get('roots',[package['root']])),parts=len(data['entries']),accounts=len(data['accounts']),installments=len(data['installments']))


def import_payment(service,p):
    package,digest=read_package(p['path'])
    if digest!=p.get('digest'):raise ValueError('O arquivo mudou. Confira a prévia novamente.')
    data=package['data'];package_id=package['package_id'];maps={name:{} for name in MODELS}
    def remap(name,identifier):return maps[name][identifier] if identifier is not None else None
    with service.db.Session.begin() as session:
        session.connection().exec_driver_sql('BEGIN IMMEDIATE')
        # A marker independent of local IDs makes re-importing this file idempotent.
        marker=session.scalar(select(Entry).where(Entry.original_json==json.dumps({'transfer_package':package_id})))
        if marker:raise ValueError('Este arquivo já foi importado. Nenhum lançamento foi duplicado.')
        for name,model in MODELS.items():
            for source in data[name]:
                values={k:v for k,v in source.items() if k!='id'}
                for key,target in (('company_id','companies'),('plan_id','plans'),('workbook_id','workbooks'),('supplier_id','suppliers'),('installment_id','installments')):
                    if key in values:values[key]=remap(target,values[key])
                for column in model.__table__.columns:
                    if column.name in values and values[column.name] and column.type.__class__.__name__=='Date':values[column.name]=date.fromisoformat(values[column.name])
                match=None
                if name=='companies':
                    tax=re.sub(r'\D','',values.get('tax_id') or '')
                    candidates=list(session.scalars(select(Company)))
                    matches=[c for c in candidates if tax and re.sub(r'\D','',c.tax_id or '')==tax or not tax and c.name==values['name'] and c.external_code==values.get('external_code','')]
                    if len(matches)>1:raise ValueError('Há mais de uma empresa correspondente no destino.')
                    match=matches[0] if matches else None
                    if match and not match.active:raise ValueError('A empresa de destino está inativa.')
                elif name=='plans':
                    match=session.scalar(select(Plan).where(Plan.company_id==values['company_id'],Plan.name==values['name']))
                    if match and (match.external_id or '')!=(values.get('external_id') or ''):raise ValueError('O plano do destino possui outro vínculo contábil.')
                elif name=='accounts':
                    from .domain import normalize
                    values['search_text']=normalize(values.get('description') or '')
                    match=session.scalar(select(Account).where(Account.company_id==values['company_id'],Account.plan_id==values['plan_id'],Account.code==values['code']))
                    if match and any(getattr(match,k)!=values[k] for k in ('description','classification','kind','active','verified')):raise ValueError(f'A conta {values["code"]} é diferente no destino. Confira o plano antes de importar.')
                elif name=='banks':
                    match=session.scalar(select(Bank).where(Bank.company_id==values['company_id'],Bank.plan_id==values['plan_id'],Bank.name==values['name']))
                    if match and any(getattr(match,k)!=values[k] for k in ('bank','agency','number','credit','active')):raise ValueError('A conta pagadora é diferente no destino. Confira o cadastro antes de importar.')
                elif name=='suppliers':
                    from .domain import normalize
                    alias=session.scalar(select(Alias).where(Alias.company_id==values['company_id'],Alias.normalized==normalize(values['name'])))
                    match=session.get(Supplier,alias.supplier_id) if alias else None
                    if match and re.sub(r'\D','',match.tax_id or '')!=re.sub(r'\D','',values.get('tax_id') or ''):raise ValueError('O fornecedor possui outro CPF/CNPJ no destino.')
                elif name=='workbooks':
                    values['mode']='manual'
                    match=session.scalar(select(Workbook).where(Workbook.company_id==values['company_id'],Workbook.plan_id==values['plan_id'],Workbook.name==values['name'],Workbook.period==values['period'],Workbook.mode=='manual'))
                elif name=='installments':values['record_key']='transfer-'+package_id+'-'+str(source['id'])
                elif name=='entries':
                    values['group_id']='transfer-'+package_id+'-'+(str(source['group_id']) if source.get('group_id') else str(source['id']))
                    values['formulas_json']='{}';values['revision']=1;values['origin']='transferencia';values['original_json']=json.dumps({'transfer_package':package_id})
                if not match:
                    match=model(**values);session.add(match);session.flush()
                if name=='suppliers':
                    from .domain import normalize
                    alias=session.scalar(select(Alias).where(Alias.company_id==match.company_id,Alias.normalized==normalize(match.name)))
                    if not alias:session.add(Alias(company_id=match.company_id,supplier_id=match.id,name=match.name,normalized=normalize(match.name)))
                maps[name][source['id']]=match.id
        for source in data['entries']:
            row=session.get(Entry,remap('entries',source['id']));meta=json.loads(source['formulas_json'] or '{}')
            if meta.get('intercompany_source'):
                meta['intercompany_source']=remap('entries',meta['intercompany_source']);meta['intercompany_source_company']=remap('companies',meta['intercompany_source_company'])
            if meta.get('intercompany_link'):
                link=meta['intercompany_link'];link['company']=remap('companies',link['company']);link['rows']={str(remap('entries',int(i))):1 for i in link['rows']}
            if meta.get('intercompany'):
                config=meta['intercompany']
                for field,target in (('company','companies'),('plan','plans'),('workbook','workbooks')):
                    if config.get(field):config[field]=remap(target,config[field])
            if meta.get('installment') and meta['installment'].get('id'):meta['installment']['id']=remap('installments',meta['installment']['id'])
            row.formulas_json=json.dumps(meta,ensure_ascii=False)
            service._audit(session,row,'__imported__',None,package_id,'Importação de arquivo portátil de lançamento')
        root=session.get(Entry,remap('entries',package['root']))
        return dict(id=root.id,company=root.company_id,plan=root.plan_id,workbook=root.workbook_id,parts=len(data['entries']),payments=len(package.get('roots',[package['root']])))
