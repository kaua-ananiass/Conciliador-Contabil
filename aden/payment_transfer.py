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
IDENTITY_KEY='portable_identity'


def json_object(raw):
    value=json.loads(raw or '{}')
    if not isinstance(value,dict):raise ValueError('Metadados de lançamento incompatíveis.')
    return value


def portable_identity(row,name,create=False):
    field='original_json' if name=='entries' else 'raw_json'
    meta=json_object(getattr(row,field))
    identity=meta.get(IDENTITY_KEY)
    if identity:
        try:identity=str(uuid.UUID(identity))
        except (ValueError,TypeError,AttributeError):raise ValueError('Identificação portátil inválida.') from None
    elif create:
        identity=str(uuid.uuid4());meta[IDENTITY_KEY]=identity
        setattr(row,field,json.dumps(meta,ensure_ascii=False))
    return identity


def record_receipt(row,package_id,identity=None):
    meta=json_object(row.original_json)
    receipts=set(meta.get('transfer_packages') or [])
    if meta.get('transfer_package'):receipts.add(meta['transfer_package'])
    receipts.add(package_id);meta['transfer_packages']=sorted(receipts)
    if identity:
        if meta.get(IDENTITY_KEY) and meta[IDENTITY_KEY]!=identity:
            meta['portable_aliases']=sorted(set(meta.get('portable_aliases') or [])|{identity})
        else:meta[IDENTITY_KEY]=identity
    row.original_json=json.dumps(meta,ensure_ascii=False)


def identity_matches(row,name,identity):
    if not identity:return False
    meta=json_object(getattr(row,'original_json' if name=='entries' else 'raw_json'))
    return identity==meta.get(IDENTITY_KEY) or identity in (meta.get('portable_aliases') or [])


def equivalent_entry(row,values):
    # Preserve local review/comments/revisions. Accounting data must agree exactly.
    fields=('company_id','plan_id','workbook_id','period','payment_date','supplier_id','supplier_name',
            'description','history','document','amount_cents','bank_name','debit','credit','installment_id','operation')
    return all(getattr(row,k)==values[k] for k in fields)


def existing_payment_root(roots,origin,data,existing,maps):
    if len(roots)<2:return roots[0] if roots else None
    active=[r for r in roots if not r.deleted]
    if len(active)==1:return active[0]
    candidates=active or roots
    sources=sorted((r for r in data['entries'] if r['company_id']==origin['company_id'] and r['group_id']==origin['group_id']),key=lambda r:r['id'])
    compatible=[]
    for root in candidates:
        targets=sorted((r for r in existing if r.company_id==root.company_id and r.group_id==root.group_id),key=lambda r:r.id)
        if len(targets)!=len(sources):continue
        agrees=True
        for row,source in zip(targets,sources):
            values=dict(source)
            for field,name in (('company_id','companies'),('plan_id','plans'),('workbook_id','workbooks'),('supplier_id','suppliers'),('installment_id','installments')):
                if values.get(field) is not None:values[field]=maps[name][values[field]]
            if isinstance(values.get('payment_date'),str):values['payment_date']=date.fromisoformat(values['payment_date'])
            if not equivalent_entry(row,values):agrees=False;break
        if agrees:compatible.append(root)
    if not compatible:raise ValueError('As versões anteriores deste pagamento possuem dados diferentes do arquivo. Confira antes de importar.')
    if active and len(compatible)!=len(active):raise ValueError('Existem pagamentos ativos divergentes com a mesma identificação. Confira antes de importar.')
    # Reuse one complete matching group; old deleted revisions remain deleted.
    return min(compatible,key=lambda r:r.id)


def legacy_entry_match(source,data,existing,maps,values):
    """Old files retain payment request UUIDs and reciprocal intercompany links.

    Never identify independent payments by amount, supplier or document alone.
    """
    meta=json_object(source['formulas_json'])
    request=meta.get('payment_request_id')
    if request:
        roots=[row for row in existing if row.company_id==values['company_id'] and row.plan_id==values['plan_id']
               and json_object(row.formulas_json).get('payment_request_id')==request
               and json_object(row.formulas_json).get('payment_root')]
        root=existing_payment_root(roots,source,data,existing,maps)
        if root is None:return None
        targets=sorted((r for r in existing if r.company_id==root.company_id and r.group_id==root.group_id),key=lambda r:r.id)
        origins=sorted((r for r in data['entries'] if r['company_id']==source['company_id'] and r['group_id']==source['group_id']),key=lambda r:r['id'])
        if len(targets)!=len(origins):raise ValueError('O pagamento já existente possui outras partidas. Confira antes de importar.')
        return targets[next(i for i,r in enumerate(origins) if r['id']==source['id'])]
    if meta.get('intercompany_source'):
        origin=next(r for r in data['entries'] if r['id']==meta['intercompany_source'])
        request=json_object(origin['formulas_json']).get('payment_request_id')
        if not request:return None
        roots=[row for row in existing if row.company_id==maps['companies'][origin['company_id']]
               and row.plan_id==maps['plans'][origin['plan_id']]
               and json_object(row.formulas_json).get('payment_request_id')==request
               and json_object(row.formulas_json).get('payment_root')]
        root=existing_payment_root(roots,origin,data,existing,maps)
        if root is not None:
            link=json_object(root.formulas_json).get('intercompany_link') or {}
            peers=[r for r in existing if str(r.id) in link.get('rows',{})
                   and json_object(r.formulas_json).get('intercompany_source')==root.id
                   and json_object(r.formulas_json).get('intercompany_source_company')==root.company_id]
            if len(peers)!=1:raise ValueError('A contrapartida existente está incompleta. Confira o vínculo antes de importar.')
            return peers[0]
    return None


def comparable_meta(meta):
    result={k:v for k,v in meta.items() if k not in ('payment_request_id',)}
    if result.get('intercompany_link'):
        result['intercompany_link']={**result['intercompany_link'],'rows':sorted(result['intercompany_link']['rows'])}
    return result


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
    from .excel_io import write_ledger,compact_ledger_rows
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
    exported_count=len(compact_ledger_rows(rows))
    path.with_suffix('.conferencia.json').write_text(json.dumps(dict(company_id=int(p['company']),periods=sorted({row.period for row in rows}),rows=exported_count,source_parts=len(rows),pending=issues,authorized_pending=p.get('allow_pending') is True),ensure_ascii=False,indent=2),encoding='utf-8')
    return dict(path=str(path),rows=exported_count,source_parts=len(rows))


def serialize(row, name):
    return {key:(getattr(row,key).isoformat() if isinstance(getattr(row,key),(date,datetime)) else getattr(row,key)) for key in FIELDS[name].split()}


def export_payment(service,p):
    from .desktop_api import scope,payment_rows
    company,plan,_=scope(service,p)
    include_installments=p.get('include_company_installments') is True
    if include_installments and p.get('range')!='all':
        raise ValueError('Para incluir todos os parcelamentos da empresa, escolha todos os meses.')
    if p.get('range'):
        initial=selected_rows(service,p);anchor=initial[0]
    else:anchor,initial=payment_rows(service,company,p['id'])
    if anchor.plan_id!=plan:raise ValueError('Pagamento de outro plano.')
    with service.db.Session.begin() as session:
        session.connection().exec_driver_sql('BEGIN IMMEDIATE')
        company_installments=[]
        if include_installments:
            company_installments=list(session.scalars(select(Installment).where(Installment.company_id==company).order_by(Installment.id).limit(MAX_ROWS+1)))
            if len(company_installments)>MAX_ROWS:raise ValueError('A empresa excede 100 mil parcelas. Exporte um conjunto menor.')
            # Bring only recorded payments linked to these schedules, including other
            # plans/months of this company. No payment is generated from a forecast.
            linked=list(session.scalars(select(Entry).where(Entry.company_id==company,Entry.deleted==False,
                Entry.installment_id.in_(select(Installment.id).where(Installment.company_id==company))).order_by(Entry.id).limit(MAX_ROWS+1)))
            selected={row.id:row for row in initial};selected.update({row.id:row for row in linked});initial=list(selected.values())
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
        installments={row.installment_id for row in rows.values() if row.installment_id}|{row.id for row in company_installments}
        # Include the complete schedule of each linked invoice, not unrelated payments.
        complete_contracts=set()
        for identifier in sorted(installments-{row.id for row in company_installments}):
            ins=session.get(Installment,identifier)
            contract=(ins.company_id,ins.plan_id,ins.document,ins.supplier_name,ins.issue_date)
            if contract in complete_contracts:continue
            complete_contracts.add(contract)
            installments.update(session.scalars(select(Installment.id).where(Installment.company_id==ins.company_id,Installment.plan_id==ins.plan_id,Installment.document==ins.document,Installment.supplier_name==ins.supplier_name,Installment.issue_date==ins.issue_date)))
        if len(installments)>MAX_ROWS:raise ValueError('O conjunto excede 100 mil parcelas. Exporte um conjunto menor.')
        schedule=[session.get(Installment,i) for i in sorted(installments)]
        plans.update(row.plan_id for row in schedule);companies.update(row.company_id for row in schedule)
        objects={'companies':[session.get(Company,i) for i in sorted(companies)],'plans':[session.get(Plan,i) for i in sorted(plans)],
                 'workbooks':[session.get(Workbook,i) for i in sorted(books)],
                 'accounts':list(session.scalars(select(Account).where(Account.plan_id.in_(plans)).order_by(Account.id))),
                 'banks':list(session.scalars(select(Bank).where(Bank.plan_id.in_(plans),Bank.name.in_({row.bank_name for row in rows.values()})))),
                 'suppliers':[session.get(Supplier,i) for i in sorted(suppliers)],
                 'installments':schedule,'entries':[rows[i] for i in sorted(rows)]}
        roots=[]
        for row in initial:
            meta=json.loads(row.formulas_json or '{}')
            if meta.get('payment_v1') and not meta.get('payment_root'):continue
            if meta.get('split_role') and meta.get('split_role')!='total':continue
            roots.append(row.id)
        identities={name:{str(row.id):portable_identity(row,name,create=True) for row in objects[name]} for name in ('entries','installments')}
        package={'format':'conciliador-payment','version':3,'identities':identities,'roots':roots or [anchor.id],'package_id':str(uuid.uuid4()),'created_at':datetime.now().isoformat(),
                 'include_company_installments':include_installments,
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
    return {'path':str(path),'parts':len(rows),'companies':len(companies),'payments':len(package['roots']),'installments':len(installments),'include_company_installments':include_installments}


def read_package(path):
    path=Path(path)
    with path.open('rb') as stream:raw=stream.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('O arquivo excede o limite de 100 MB.')
    try:
        package=json.loads(raw.decode('utf-8-sig'))
        if package.get('format')!='conciliador-payment' or package.get('version') not in (1,2,3):raise ValueError()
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
        if package['version']==3:
            identities=package['identities']
            if not isinstance(identities,dict) or set(identities)!={'entries','installments'}:raise ValueError()
            for name,items in identities.items():
                if not isinstance(items,dict) or set(items)!={str(i) for i in indexes[name]}:raise ValueError()
                keys=[str(uuid.UUID(v)) for v in items.values()]
                if len(keys)!=len(set(keys)) or keys!=list(items.values()):raise ValueError()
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
                period=root['period'],periods=sorted({row['period'] for row in data['entries']}),payments=len(package.get('roots',[package['root']])),parts=len(data['entries']),accounts=len(data['accounts']),installments=len(data['installments']),include_company_installments=package.get('include_company_installments') is True)


def import_payment(service,p):
    package,digest=read_package(p['path'])
    if digest!=p.get('digest'):raise ValueError('O arquivo mudou. Confira a prévia novamente.')
    data=package['data'];package_id=package['package_id'];maps={name:{} for name in MODELS}
    identities=package.get('identities',{}) if package['version']==3 else {}
    restored=set();reused=set();reused_installments=set();used_installments=set();existing_entries=None;used_entries=set()
    def remap(name,identifier):return maps[name][identifier] if identifier is not None else None
    with service.db.Session.begin() as session:
        session.connection().exec_driver_sql('BEGIN IMMEDIATE')
        # A marker independent of local IDs makes re-importing this file idempotent.
        previous=[row for row in session.scalars(select(Entry).where(Entry.original_json.contains(package_id))) if json_object(row.original_json).get('transfer_package')==package_id or package_id in (json_object(row.original_json).get('transfer_packages') or [])]
        if previous and not (p.get('restore_deleted') is True and any(row.deleted for row in previous)):
            raise ValueError('Este arquivo já foi importado. Nenhum lançamento foi duplicado.')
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
                    match=session.scalar(select(Workbook).where(Workbook.company_id==values['company_id'],Workbook.plan_id==values['plan_id'],Workbook.name==values['name'],Workbook.period==values['period'],Workbook.mode.in_(['manual','excluded'])))
                    if match:match.mode='manual'
                elif name=='installments':
                    from .parcelamentos import record_key
                    identity=identities.get(name,{}).get(str(source['id']))
                    candidates=list(session.scalars(select(Installment).where(Installment.company_id==values['company_id'],Installment.plan_id==values['plan_id'])))
                    natural_key=record_key(values)
                    matches=[r for r in candidates if identity_matches(r,name,identity) and record_key({field:getattr(r,field) for field in ('document','supplier_name','issue_date','number')})==natural_key]
                    # Older exports already carried a fiscal invoice identity in the schedule.
                    if not matches:
                        fiscal_key=json_object(values['raw_json']).get('fiscal_record_key')
                        if fiscal_key:
                            matches=[r for r in candidates if json_object(r.raw_json).get('fiscal_record_key')==fiscal_key and r.number==values['number'] and r.document==values['document'] and r.supplier_name==values['supplier_name'] and r.issue_date==values['issue_date']]
                    if not matches:
                        natural_key=record_key(values)
                        matches=[r for r in candidates if record_key({field:getattr(r,field) for field in ('document','supplier_name','issue_date','number')})==natural_key]
                    if len(matches)>1:
                        # Some older schedules copied one portable identity to every month.
                        # An identity alone must never make different installment numbers collide.
                        natural_key=record_key(values)
                        matches=[r for r in matches if record_key({field:getattr(r,field) for field in ('document','supplier_name','issue_date','number')})==natural_key]
                        if len(matches)>1:
                            fields=('company_id','plan_id','document','supplier_name','issue_date','invoice_cents','number','total','amount_cents','paid_date','active')
                            equal=[r for r in matches if all(getattr(r,k)==values[k] for k in fields)]
                            if len(equal)!=len(matches):raise ValueError('Parcelas correspondentes possuem valores diferentes. Confira o parcelamento antes de importar.')
                            incoming_ids=[identities.get('entries',{}).get(str(e['id'])) for e in data['entries'] if e.get('installment_id')==source['id']]
                            linked_ids={e.installment_id for e in session.scalars(select(Entry).where(Entry.installment_id.in_([r.id for r in matches]))) if any(identity_matches(e,'entries',i) for i in incoming_ids if i)}
                            preferred=[r for r in matches if r.id in linked_ids]
                            if len(preferred)>1:raise ValueError('Pagamentos existentes apontam para parcelas diferentes. Confira os vínculos antes de importar.')
                            exact=[r for r in matches if r.record_key==natural_key]
                            matches=preferred or exact or [min(matches,key=lambda r:r.id)]
                    if len(matches)>1:raise ValueError('Parcelas correspondentes possuem dados ambíguos. Confira o parcelamento antes de importar.')
                    match=matches[0] if matches else None
                    if match:
                        if match.id in used_installments:raise ValueError('O arquivo contém a mesma parcela mais de uma vez. Confira antes de importar.')
                        reused_installments.add(match.id)
                    if match and any(getattr(match,k)!=values[k] for k in ('company_id','plan_id','document','supplier_name','issue_date','invoice_cents','number','total','amount_cents','paid_date','active')):
                        raise ValueError('Uma parcela já existente foi alterada. Confira antes de importar; nenhum registro foi duplicado.')
                    values['record_key']=record_key(values)
                    if not match:
                        meta=json_object(values['raw_json']);meta[IDENTITY_KEY]=identity or str(uuid.uuid4());values['raw_json']=json.dumps(meta,ensure_ascii=False)
                    else:
                        previous=json_object(match.raw_json);incoming=json_object(values['raw_json'])
                        if previous.get('scheduled_date') and incoming.get('scheduled_date') and previous['scheduled_date']!=incoming['scheduled_date']:
                            raise ValueError('Uma parcela já existente possui outra data prevista. Confira antes de importar; nenhum registro foi duplicado.')
                        for key,value in incoming.items():
                            if key not in (IDENTITY_KEY,'portable_aliases') and (key not in previous or previous[key] is None):previous[key]=value
                        match.raw_json=json.dumps(previous,ensure_ascii=False)
                        if not match.notes:match.notes=values['notes']
                elif name=='entries':
                    if existing_entries is None:existing_entries=list(session.scalars(select(Entry)))
                    identity=identities.get(name,{}).get(str(source['id']))
                    matches=[r for r in existing_entries if identity_matches(r,name,identity)]
                    if len(matches)>1:
                        chosen=legacy_entry_match(source,data,existing_entries,maps,values)
                        if chosen is None or chosen.id not in {r.id for r in matches}:raise ValueError('As partidas correspondentes possuem vínculos incompatíveis. Confira antes de importar.')
                        matches=[chosen]
                    match=matches[0] if matches else legacy_entry_match(source,data,existing_entries,maps,values)
                    if not match and not json_object(source['formulas_json']).get('payment_request_id') and not json_object(source['formulas_json']).get('intercompany_source'):
                        ambiguous=[r for r in existing_entries if json_object(r.original_json).get('transfer_package') and equivalent_entry(r,values)]
                        if ambiguous:
                            raise ValueError('Um arquivo antigo contém uma partida semelhante, sem identificação permanente. Reexporte os períodos na versão atual para conferir sem duplicar.')
                    if match:
                        if match.deleted:
                            if not p.get('restore_deleted'):raise ValueError('O pagamento correspondente foi excluído no destino. Confirme a restauração ao importar.')
                            restored.add(match.id)
                        if match.id in used_entries or not equivalent_entry(match,values):
                            raise ValueError('Um pagamento já existente foi alterado. Confira os dois arquivos antes de importar; nenhum registro foi duplicado.')
                        used_entries.add(match.id);reused.add(match.id)
                        if match.id in restored:match.deleted=False;match.revision+=1
                    values['group_id']='transfer-'+package_id+'-'+(str(source['group_id']) if source.get('group_id') else str(source['id']))
                    values['formulas_json']='{}';values['revision']=1;values['origin']='transferencia';values['original_json']=json.dumps({'transfer_package':package_id})
                if not match:
                    match=model(**values);session.add(match);session.flush()
                if name=='suppliers':
                    from .domain import normalize
                    alias=session.scalar(select(Alias).where(Alias.company_id==match.company_id,Alias.normalized==normalize(match.name)))
                    if not alias:session.add(Alias(company_id=match.company_id,supplier_id=match.id,name=match.name,normalized=normalize(match.name)))
                maps[name][source['id']]=match.id
                if name=='installments':
                    if match.id not in reused_installments:match.record_key=values['record_key']
                    used_installments.add(match.id)
                if name=='installments' and identity and not identity_matches(match,name,identity):
                    meta=json_object(match.raw_json)
                    if meta.get(IDENTITY_KEY):meta['portable_aliases']=sorted(set(meta.get('portable_aliases') or [])|{identity})
                    else:meta[IDENTITY_KEY]=identity
                    match.raw_json=json.dumps(meta,ensure_ascii=False)
        groups={}
        for source in data['entries']:
            if source.get('group_id'):
                groups.setdefault((source['company_id'],source['group_id']),[]).append(maps['entries'][source['id']])
        for identifiers in groups.values():
            if any(i in reused for i in identifiers) and any(i not in reused for i in identifiers):
                raise ValueError('O conjunto de partidas de um pagamento existente mudou. Confira antes de importar; nenhum registro foi duplicado.')
        for source in data['entries']:
            row=session.get(Entry,remap('entries',source['id']));meta=json.loads(source['formulas_json'] or '{}')
            if meta.get('intercompany_source'):
                meta['intercompany_source']=remap('entries',meta['intercompany_source']);meta['intercompany_source_company']=remap('companies',meta['intercompany_source_company'])
            if meta.get('intercompany_link'):
                link=meta['intercompany_link'];link['company']=remap('companies',link['company']);link['rows']={str(remap('entries',int(i))):session.get(Entry,remap('entries',int(i))).revision for i in link['rows']}
            if meta.get('intercompany'):
                config=meta['intercompany']
                for field,target in (('company','companies'),('plan','plans'),('workbook','workbooks')):
                    if config.get(field):config[field]=remap(target,config[field])
            if meta.get('installment') and meta['installment'].get('id'):meta['installment']['id']=remap('installments',meta['installment']['id'])
            if row.id in reused:
                if comparable_meta(json_object(row.formulas_json))!=comparable_meta(meta):
                    raise ValueError('O vínculo ou os detalhes de um pagamento já existente foram alterados. Confira antes de importar; nenhum registro foi duplicado.')
                if row.id in restored:row.formulas_json=json.dumps(meta,ensure_ascii=False)
            else:row.formulas_json=json.dumps(meta,ensure_ascii=False)
            record_receipt(row,package_id,identities.get('entries',{}).get(str(source['id'])) or portable_identity(row,'entries') or str(uuid.uuid4()))
            service._audit(session,row,'__transfer_reused__' if row.id in reused else '__imported__',None,package_id,'Partida existente preservada' if row.id in reused else 'Importação de arquivo portátil de lançamento')
        root=session.get(Entry,remap('entries',package['root']))
        return dict(id=root.id,company=root.company_id,plan=root.plan_id,workbook=root.workbook_id,parts=len(data['entries']),
                    restored_parts=len(restored),imported_parts=len(data['entries'])-len(reused),reused_parts=len(reused),payments=len(package.get('roots',[package['root']])),
                    imported_installments=len(data['installments'])-len(reused_installments),reused_installments=len(reused_installments))
