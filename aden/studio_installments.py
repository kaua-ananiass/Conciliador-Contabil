"""Monthly installment previews and atomic links for the Studio payment editor."""
import calendar
import json
from datetime import date
from sqlalchemy import select
from .domain import parse_date
from .models import Installment, Entry
from .parcelamentos import calculated_installments, document_matches


def linked_metadata(s,entry):
    if not entry.installment_id:return None
    with s.db.Session() as session:
        row=session.get(Installment,entry.installment_id)
        if not row or row.company_id!=entry.company_id or row.plan_id!=entry.plan_id:return None
        return dict(id=row.id,number=row.number,total=row.total,amount_cents=row.amount_cents,invoice_cents=row.invoice_cents,document=row.document,supplier=row.supplier_name,scheduled_date=json.loads(row.raw_json or '{}').get('scheduled_date'))


def preview(config):
    note=config.get('note') or {}
    total=config.get('total');current=config.get('current');amount=config.get('boleto_cents')
    amounts=calculated_installments(note.get('amount_cents'),amount,total,current)
    day=parse_date(config.get('current_date'))
    if not day:raise ValueError('Informe a data de referência da parcela atual.')
    dates=config.get('scheduled_dates')
    if dates is not None:
        if not isinstance(dates,list) or len(dates)!=total:raise ValueError('Confira as datas de todas as parcelas.')
        dates=[parse_date(value) for value in dates]
        if any(value is None for value in dates):raise ValueError('Informe datas válidas para as parcelas.')
    else:
        dates=[]
        for number in range(1,total+1):
            month=day.year*12+day.month-1+number-current;year,index=divmod(month,12)
            dates.append(date(year,index+1,min(day.day,calendar.monthrange(year,index+1)[1])))
    return dict(amounts=amounts,scheduled_dates=[d.isoformat() for d in dates],rows=[dict(number=i+1,total=total,amount_cents=amounts[i],scheduled_date=dates[i].isoformat(),current=i+1==current) for i in range(total)],invoice_cents=note['amount_cents'])


def catalog(s,company,plan,document,entry_id=None,supplier='',installment_id=None):
    from .domain import normalize
    rows=[row for row in s.installments(company,plan) if document_matches(document,row.document)] if document else []
    other_matches=sum(normalize(row.supplier_name)!=normalize(supplier) for row in rows) if supplier else 0
    if installment_id:
        with s.db.Session() as session:
            selected=s._scope(session,Installment,company,int(installment_id))
            if selected.plan_id!=plan or not document_matches(document,selected.document):raise ValueError('Parcela de outro plano ou documento.')
            rows=[row for row in rows if normalize(row.supplier_name)==normalize(selected.supplier_name) and row.issue_date==selected.issue_date]
    elif supplier:rows=[row for row in rows if normalize(row.supplier_name)==normalize(supplier)]
    with s.db.Session() as session:
        own=session.get(Entry,int(entry_id)) if entry_id else None
        links=list(session.scalars(select(Entry).where(Entry.company_id==company,Entry.plan_id==plan,Entry.deleted==False,Entry.installment_id.is_not(None))))
        result=[]
        for row in rows:
            metadata=json.loads(row.raw_json or '{}')
            linked=any(entry.installment_id==row.id and not (own and own.company_id==company and own.plan_id==plan and (entry.id==own.id or own.group_id and entry.group_id==own.group_id)) for entry in links)
            result.append(dict(id=row.id,number=row.number,total=row.total,amount_cents=row.amount_cents,invoice_cents=row.invoice_cents,supplier=row.supplier_name,document=row.document,scheduled_date=metadata.get('scheduled_date'),linked=linked))
        return dict(rows=result,other_supplier_matches=other_matches)


def bind(s,session,company,plan,config,paid,form):
    if not config:return None
    if config.get('id'):
        row=s._scope(session,Installment,company,int(config['id']))
        if row.plan_id!=plan or not row.active:raise ValueError('Parcela indisponível neste plano.')
    else:
        computed=preview(config);note=config.get('note') or {}
        if not document_matches(form.get('document',''),note.get('number','')):raise ValueError('A nota mudou. Confira o parcelamento antes de salvar.')
        contract=s.create_fiscal_installment_contract(company,plan,note,config['total'],config['current'],config['boleto_cents'],form.get('supplier_name'),_session=session)
        for identifier,day in zip(contract['ids'],computed['scheduled_dates']):
            item=session.get(Installment,identifier);metadata=json.loads(item.raw_json or '{}');metadata['scheduled_date']=day;item.raw_json=json.dumps(metadata,ensure_ascii=False)
        row=session.get(Installment,contract['current_id'])
    if not document_matches(form.get('document',''),row.document) or paid!=row.amount_cents:raise ValueError('O documento ou valor pago difere da parcela. Revise o parcelamento.')
    return dict(id=row.id,number=row.number,total=row.total,amount_cents=row.amount_cents,invoice_cents=row.invoice_cents,document=row.document,supplier=row.supplier_name,scheduled_date=json.loads(row.raw_json or '{}').get('scheduled_date'))
