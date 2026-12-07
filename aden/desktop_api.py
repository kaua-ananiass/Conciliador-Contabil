"""Tauri JSON bridge. No UI, SQL supplied by callers, or persisted credentials."""
import argparse,json,sys,uuid
from contextlib import nullcontext
from datetime import date,datetime
from pathlib import Path
from sqlalchemy import select
from .database import Database
from .service import Service
from .models import Company,Entry
from .domain import br_money,money,parse_date,compose_history


def plain(value):
    if isinstance(value,(date,datetime)):return value.isoformat()
    if isinstance(value,dict):return {str(k):plain(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [plain(x) for x in value]
    if hasattr(value,'__table__'):return {c.name:plain(getattr(value,c.name)) for c in value.__table__.columns}
    return value


def scope(s,p):
    c=int(p['company']);plan=int(p['plan'])
    with s.db.Session() as session:
        s._plan(session,c,plan)
        company=session.get(Company,c)
        if not company or not company.active:raise ValueError('Empresa indisponível.')
    return c,plan,company


def profile(db,kind):
    path=db.directory/('fiscal_conexao.json' if kind=='fiscal' else 'alterdata_conexao.json')
    defaults=dict(host='127.0.0.1',port=5432,dbname='ALTERDATA_PACK',user='conciliador_leitura',sslmode='prefer')
    return {**defaults,**(json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {})}


def payment_rows(s,c,identifier):
    e=s.entry(c,int(identifier))
    if e.deleted:raise ValueError('Pagamento excluído.')
    meta=json.loads(e.formulas_json or '{}')
    if meta.get('payment_v1'):
        rows=[x for x in s.entries(c,e.period,workbook_id=e.workbook_id) if x.group_id==e.group_id]
        anchor=next((x for x in rows if json.loads(x.formulas_json or '{}').get('payment_root')),e)
        return anchor,rows
    legacy=s.split_entry(c,e.id)
    return (legacy['anchor'],legacy['rows']) if legacy else (e,[e])


def get_payment(s,p):
    c,plan,_=scope(s,p);e,rows=payment_rows(s,c,p['id'])
    if e.plan_id!=plan:raise ValueError('Pagamento de outro plano.')
    meta=json.loads(e.formulas_json or '{}');parts=[]
    if meta.get('intercompany_source'):
        raise ValueError('Esta é uma contrapartida vinculada. Edite ou exclua o pagamento na empresa de origem para atualizar os dois lados.')
    for row in rows:
        rm=json.loads(row.formulas_json or '{}')
        for side in ('debit','credit'):
            code=getattr(row,side)
            if code:parts.append(dict(code=code,side=side,amount=br_money(row.amount_cents),name=rm.get('payment_name',rm.get('split_name','') if rm.get('split_role')=='charge' else ''),document=rm.get('payment_part_document',row.document),id=row.id))
    total=meta.get('payment_total_cents',e.amount_cents or 0)
    return dict(id=e.id,workbook=e.workbook_id,revision=e.revision,revisions={x.id:x.revision for x in rows},intercompany=meta.get('intercompany'),editable=bool(meta.get('payment_v1') or len(rows)==1 and not e.group_id),form=dict(payment_date=plain(e.payment_date) or '',supplier_name=e.supplier_name,document=meta.get('payment_document',e.document),description=meta.get('payment_description',e.description),bank_name=e.bank_name,amount=br_money(total),reviewed=e.reviewed,internal_comment=e.internal_comment or ''),parts=parts)


def save_payment(s,p,_session=None):
    c,plan,_=scope(s,p);form=dict(p.get('form') or {});total=money(form.get('amount'));parts=p.get('parts') or []
    if total is None or total<=0:raise ValueError('Informe o valor total pago.')
    if not form.get('supplier_name','').strip():raise ValueError('Informe o fornecedor.')
    if not parse_date(form.get('payment_date')):raise ValueError('Informe a data do pagamento.')
    if not 2<=len(parts)<=100:raise ValueError('Adicione as partidas de débito e crédito.')
    prepared=[];accounts={a.code:a for a in s.account_search(c,plan)}
    for part in parts:
        code=str(part.get('code','')).strip();side=part.get('side');amount=money(part.get('amount'))
        if side not in ('debit','credit') or amount is None or amount<=0:raise ValueError('Cada partida precisa de lado e valor positivo.')
        a=accounts.get(code)
        if not a or not a.active or not a.verified or a.kind!='analitica':raise ValueError(f'A conta {code or "em branco"} precisa ser analítica, ativa e confirmada neste plano.')
        prepared.append(dict(code=code,side=side,amount=amount,name=str(part.get('name','')).strip(),document=str(part.get('document','')).strip()))
    for side in ('debit','credit'):
        if sum(x['amount'] for x in prepared if x['side']==side)!=total:raise ValueError('Débitos e créditos precisam fechar exatamente com o valor pago.')
    request_id=str(p.get('request_id',''));uuid.UUID(request_id)
    from . import intercompany
    relation=intercompany.prepare(s,c,plan,p['period'],p.get('intercompany'),prepared)
    group='pay-'+request_id;identifier=p.get('id');existing=None
    if identifier:
        loaded=get_payment(s,p)
        identifier=loaded['id']
        if not loaded['editable']:raise ValueError('Este grupo antigo deve ser editado na versão anterior para preservar seus vínculos.')
    with (nullcontext(_session) if _session is not None else s.db.Session.begin()) as session:
        if _session is None:session.connection().exec_driver_sql('BEGIN IMMEDIATE')
        if not identifier:
            previous=session.scalar(select(Entry).where(Entry.company_id==c,Entry.plan_id==plan,Entry.group_id==group,Entry.deleted==False))
            if previous:return dict(id=previous.id,replayed=True)
        old=[]
        old_peers=[]
        if identifier:
            existing=s._scope(session,Entry,c,int(identifier))
            if existing.plan_id!=plan or existing.deleted:raise ValueError('Pagamento indisponível.')
            old=list(session.scalars(select(Entry).where(Entry.company_id==c,Entry.group_id==existing.group_id,Entry.deleted==False).order_by(Entry.id))) if existing.group_id else [existing]
            actual={str(x.id):x.revision for x in old};expected={str(k):v for k,v in (p.get('revisions') or {}).items()}
            if actual!=expected:raise ValueError('O pagamento mudou em outra janela. Reabra antes de salvar.')
            old_peers=intercompany.peers(session,existing)
            group=existing.group_id or group
        values={k:form.get(k,'') for k in ('payment_date','supplier_name','document','description','bank_name')}
        values.update(period=p['period'],workbook_id=int(p['workbook']),group_id=group,reviewed=form.get('reviewed') is True,history_auto=True)
        ids=[]
        for i,part in enumerate(prepared):
            description=' - '.join(x for x in (values['description'],part['name']) if x)
            record=dict(values,document=part['document'] or values['document'],description=description,amount=br_money(part['amount']),debit=part['code'] if part['side']=='debit' else '',credit=part['code'] if part['side']=='credit' else '')
            entry_id=s.save_entry(c,plan,record,old[i].id if i<len(old) else None,reason='Pagamento no Aden Studio',_session=session)
            row=s._scope(session,Entry,c,entry_id);meta=json.loads(row.formulas_json or '{}');meta.update(payment_v1=True,payment_root=i==0,payment_total_cents=total,payment_request_id=request_id,payment_name=part['name'],payment_part_document=part['document'],payment_document=values['document'],payment_description=values['description'])
            meta.pop('intercompany_link',None);meta['intercompany']=relation
            row.formulas_json=json.dumps(meta,ensure_ascii=False);row.internal_comment=str(form.get('internal_comment','')).strip();ids.append(entry_id)
        for row in old[len(prepared):]:s._audit(session,row,'__deleted__',False,True,'Remover partida do pagamento');row.deleted=True;row.revision+=1
        intercompany.retire(s,session,old_peers)
        if relation:
            source=session.get(Entry,ids[0])
            link=intercompany.create_peer(s,session,source,values,relation,total)
            meta=json.loads(source.formulas_json);meta['intercompany_link']=link;meta['intercompany']=relation;source.formulas_json=json.dumps(meta,ensure_ascii=False)
        return dict(id=ids[0],parts=len(ids))


def dispatch(s,request):
    action=request.get('action');p=request.get('payload') or {}
    if action=='bootstrap':
        return dict(companies=plain(s.companies()),profiles={k:profile(s.db,k) for k in ('fiscal','contabil')},version='0.3.0')
    if action=='create_company':return dict(id=s.create_company(p.get('name',''),p.get('tax_id',''),seed_rules=False))
    if action in ('lumen_status','lumen_sync','lumen_save_config','lumen_import_config','lumen_link'):
        from . import lumen,lumen_credentials
        if action=='lumen_save_config':lumen_credentials.save(s.db.directory,p.get('config') or {})
        elif action=='lumen_import_config':lumen_credentials.import_env(s.db.directory,p['path'])
        elif action=='lumen_sync':return plain(lumen.synchronize(s))
        elif action=='lumen_link':return plain(lumen.link(s,p['client'],p['company'],p.get('remove') is True))
        return plain(lumen.status(s))
    if action=='link_accounting_companies':
        from . import alterdata,company_catalog
        settings={k:v for k,v in (p.get('settings') or profile(s.db,'contabil')).items() if k in ('host','port','dbname','user','sslmode')}
        password=str(p.get('password',''))
        if not password:raise ValueError('Informe a senha do Contábil nesta sessão.')
        bundle=alterdata.read_company_catalog(settings,password)
        result=company_catalog.register(s,bundle)
        alterdata.save_profile(s.db.directory/'alterdata_conexao.json',settings)
        return {**result,'companies':plain(s.companies())}
    c,plan,company=scope(s,p)
    if action=='guia_query':
        from .guia_queries import query
        return query(s,p,c,plan,company)
    if action in ('guia_context','guia_prepare','guia_apply','guia_dismiss','guia_rules','guia_rule_values','guia_rule_save','guia_rule_toggle','guia_rule_delete'):
        from . import guia
        return guia.dispatch(s,action,p,c,plan,company)
    if action=='context':return dict(workbooks=plain(s.workbooks(c,plan)),accounts=plain(s.account_search(c,plan)),banks=plain(s.banks(c,plan)),history_status=plain(s.alterdata_history_status(c,plan)))
    if action=='plans':return plain(s.plans(c))
    if action=='create_workbook':return dict(id=s.create_workbook(c,plan,p.get('name',''),p.get('period','')))
    if action=='list':
        workbook=int(p['workbook']);books={w.id:w for w in s.workbooks(c,plan)}
        if p.get('all_months') is True:
            rows=[e for e in s.entries(c) if e.plan_id==plan]
        else:
            if workbook not in books:raise ValueError('Planilha não pertence ao plano atual.')
            rows=s.entries(c,books[workbook].period,workbook_id=workbook)
        groups={};result=[]
        for e in rows:
            meta=json.loads(e.formulas_json or '{}')
            if meta.get('payment_v1') and not meta.get('payment_root'):continue
            if meta.get('split_role') and meta.get('split_role')!='total':continue
            result.append({**plain(e),'amount_cents':meta.get('payment_total_cents',e.amount_cents),'description':meta.get('payment_description',e.description)})
        return dict(rows=result,raw_count=len(rows))
    if action=='payment':return get_payment(s,p)
    if action=='save_payment':return save_payment(s,p)
    if action=='identify_payment_bank':
        from .intercompany import identify
        return identify(s,c,plan,str(p.get('bank_name','')).strip(),p['period'])
    if action=='intercompany_rule':
        with s.db.Session() as session:
            rows=session.scalars(select(Entry).where(Entry.company_id==c,Entry.plan_id==plan,Entry.bank_name==str(p.get('bank_name','')),Entry.deleted==False).order_by(Entry.id.desc()))
            for row in rows:
                meta=json.loads(row.formulas_json or '{}')
                if meta.get('payment_root') and meta.get('intercompany'):return meta['intercompany']
        return None
    if action=='local_suppliers':return [dict(name=x.name,tax_id=x.tax_id or '',source='Aden',code=str(x.id),notes_count=0) for x in s.supplier_search(c) if x.active]
    if action=='suggestions':return plain(s.suggest_history_accounts(c,plan,p.get('supplier',''),p.get('operation','payments')))
    if action=='export':
        book=next((b for b in s.workbooks(c,plan) if b.id==int(p['workbook'])),None)
        if not book:raise ValueError('Planilha inválida.')
        rows=s.entries(c,book.period,workbook_id=book.id);path=Path(p['path'])
        if path.suffix.lower()!='.xlsx':raise ValueError('Escolha um arquivo .xlsx.')
        s.export(c,book.period,path,p.get('allow_pending') is True,entry_ids=[e.id for e in rows]);return dict(path=str(path),rows=len(rows))
    if action=='delete':
        e,rows=payment_rows(s,c,p['id'])
        if json.loads(e.formulas_json or '{}').get('intercompany_source'):
            raise ValueError('Exclua o pagamento na empresa de origem para remover também esta contrapartida.')
        if e.plan_id!=plan or e.workbook_id!=int(p['workbook']):raise ValueError('Pagamento fora da planilha.')
        expected={int(k):v for k,v in p.get('revisions',{}).items()}
        if json.loads(e.formulas_json or '{}').get('intercompany_link'):
            from . import intercompany
            s.db.backup('antes_excluir_entre_empresas')
            with s.db.Session.begin() as session:
                session.connection().exec_driver_sql('BEGIN IMMEDIATE')
                source=session.get(Entry,e.id)
                current=[session.get(Entry,r.id) for r in rows]
                if any(r.deleted for r in current) or {r.id:r.revision for r in current}!=expected:raise ValueError('O pagamento mudou. Reabra antes de excluir.')
                linked=intercompany.peers(session,source)
                intercompany.retire(s,session,[*current,*linked])
                return len(current)+len(linked)
        return s.delete_entries(c,plan,e.workbook_id,[r.id for r in rows],expected)
    if action in ('connection_test','sync_accounts','ensure_company_plan','sync_history','fiscal','fiscal_suppliers'):
        from . import alterdata,fiscal
        kind='fiscal' if action in ('fiscal','fiscal_suppliers') else p.get('kind','contabil')
        settings={k:v for k,v in (p.get('settings') or profile(s.db,kind)).items() if k in ('host','port','dbname','user','sslmode')};password=str(p.get('password',''))
        if not password:raise ValueError('Informe a senha da conexão. Ela permanece somente na sessão.')
        if action=='connection_test':
            result=alterdata.diagnose(settings,password);alterdata.save_profile(s.db.directory/('fiscal_conexao.json' if kind=='fiscal' else 'alterdata_conexao.json'),settings)
            return dict(database=result['database'],read_only=result['read_only'])
        if action in ('sync_accounts','ensure_company_plan'):
            existing=s.account_search(c,plan)
            if action=='ensure_company_plan' and existing:return dict(count=len(existing),cached=True)
            selected=next(x for x in s.plans(c) if x.id==plan)
            bundle=alterdata.read_company_plan(settings,password,p.get('external_code') or company.external_code,external_plan=selected.external_id or None)
            return dict(count=s.sync_alterdata(c,plan,bundle,backup=bool(existing)))
        if not company.external_code:raise ValueError('Sincronize o plano contábil para vincular esta empresa ao Alterdata.')
        if action=='sync_history':
            bundle=alterdata.read_company_history(settings,password,company.external_code,p['start'],p['end']);return plain(s.sync_alterdata_history(c,plan,bundle))
        if action=='fiscal_suppliers':return plain(fiscal.fiscal_supplier_catalog(settings,password,company.external_code,company.tax_id))
        return plain(fiscal.find_fiscal_notes(settings,password,company.external_code,p.get('document',''),company.tax_id,supplier_name=p.get('supplier_name'),offset=p.get('offset',0),document_prefix=p.get('document_prefix') is True))
    raise ValueError('Ação indisponível nesta versão.')


def handle(directory,request):
    db=Database(directory)
    try:
        s=Service(db)
        if request.get('action')=='plans':
            company=int(request.get('payload',{}).get('company',0))
            if not any(c.id==company for c in s.companies()):raise ValueError('Empresa inválida.')
            return plain(s.plans(company))
        return dispatch(s,request)
    finally:db.engine.dispose()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data-dir',required=True);args=parser.parse_args();request={}
    try:
        request=json.loads(sys.stdin.buffer.read(2000000).decode('utf-8-sig'));result=dict(ok=True,data=handle(args.data_dir,request))
    except Exception as error:
        message=str(error);secret=str((request.get('payload') or {}).get('password','')) if isinstance(request,dict) else ''
        if secret:message=message.replace(secret,'[senha omitida]')
        result=dict(ok=False,error=message or 'Não foi possível concluir.')
    sys.stdout.buffer.write(json.dumps(result,ensure_ascii=False,default=str).encode('utf-8'))
if __name__=='__main__':main()
