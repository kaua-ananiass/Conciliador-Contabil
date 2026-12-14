"""Histórico de parcelamentos de todas as competências, sem presumir pagamentos."""
import hashlib
import json
import re
from .domain import normalize,money
from .parcelamentos import document_key, document_installment_hint


def history(s, company, plan, search='', page=0):
    if not isinstance(search,str) or len(search)>150 or type(page) is not int or not 0<=page<=1000:
        raise ValueError('Filtro de parcelamentos inválido.')
    entries=[entry for entry in s.entries(company) if entry.plan_id==plan]
    books={book.id:book for book in s.workbooks(company,plan)}
    groups={};part_groups={}
    def group(document,supplier,issued,source,total,invoice=None):
        key=(document_key(document),normalize(supplier),str(issued or ''),source)
        if key not in groups:
            digest=hashlib.sha256(json.dumps(key).encode()).hexdigest()
            groups[key]=dict(key=digest,color=int(digest[:6],16)%6,document=document,supplier=supplier,
                             issue_date=str(issued) if issued else None,source=source,total=total,
                             invoice_cents=invoice,rows=[],warnings=[])
        result=groups[key]
        if result['invoice_cents'] is None and invoice is not None:result['invoice_cents']=invoice
        if result['total']!=total:
            result['warnings']=['Há quantidades de parcelas diferentes nos registros. Confira o histórico.']
            result['total']=max(result['total'],total)
        return result
    for part in s.installments(company,plan):
        target=group(part.document,part.supplier_name,part.issue_date,'registered',part.total,part.invoice_cents)
        meta=json.loads(part.raw_json or '{}')
        row=dict(id=part.id,number=part.number,total=part.total,amount_cents=part.amount_cents,
                 scheduled_date=meta.get('scheduled_date'),paid_date=part.paid_date.isoformat() if part.paid_date else None,
                 payments=[])
        target['rows'].append(row);part_groups[part.id]=(target,row)
    # Cada pagamento múltiplo é contado uma vez, preservando seu identificador para abertura.
    seen=set()
    for entry in entries:
        meta=json.loads(entry.formulas_json or '{}')
        if meta.get('payment_v1') and not meta.get('payment_root'):continue
        key=(entry.workbook_id,entry.group_id) if entry.group_id else ('entry',entry.id)
        if key in seen:continue
        seen.add(key)
        if meta.get('intercompany_source'):continue
        payment=dict(id=entry.id,date=entry.payment_date.isoformat() if entry.payment_date else None,
                     period=entry.period,workbook=books[entry.workbook_id].name if entry.workbook_id in books else '',
                     amount_cents=entry.amount_cents,bank_name=entry.bank_name)
        if meta.get('payment_v1'):
            payment['amount_cents']=meta.get('payment_total_cents')
        elif entry.group_id and (entry.installment_id or 'parcel' in str(entry.description or '').casefold() or document_installment_hint(entry.document)):
            from .desktop_api import get_payment
            try:
                loaded=get_payment(s,dict(company=company,plan=plan,id=entry.id))
                payment['amount_cents']=money(loaded['form']['amount']);payment['id']=loaded['id']
            except ValueError:payment['amount_cents']=None
        if entry.installment_id in part_groups:
            part_groups[entry.installment_id][1]['payments'].append(payment);continue
        if entry.installment_id:continue
        match=re.search(r'\bparcel(?:a|amento)\s*(\d{1,3})\s*/\s*(\d{1,3})\b',str(meta.get('payment_description',entry.description) or '').casefold())
        hint=document_installment_hint(entry.document)
        if not match and not hint:continue
        number,total=(int(match[1]),int(match[2])) if match else (hint[1],hint[2])
        if not 1<=number<=total<=360 or total<2:continue
        document=hint[0] if hint else meta.get('payment_document',entry.document)
        if not document or not entry.supplier_name:continue
        target=group(document,entry.supplier_name,None,'detected',total)
        target['rows'].append(dict(id=None,number=number,total=total,amount_cents=payment['amount_cents'],
                                  scheduled_date=None,paid_date=None,payments=[payment]))
    result=[]
    for target in groups.values():
        by_number={}
        for row in target['rows']:by_number.setdefault(row['number'],[]).append(row)
        if any(len(rows)>1 for rows in by_number.values()):
            target['warnings'].append('Mais de um registro indica a mesma parcela. Verifique possíveis duplicidades.')
        target['recorded_count']=sum(any(row['paid_date'] or row['payments'] for row in rows) for rows in by_number.values())
        target['remaining_count']=max(0,target['total']-target['recorded_count'])
        target['recorded_cents']=sum(payment['amount_cents'] or 0 for row in target['rows'] for payment in row['payments'])
        target['last_payment']=max((p['date'] or '' for row in target['rows'] for p in row['payments']),default='')
        target['rows'].sort(key=lambda row:row['number'])
        if target['source']=='detected':
            target['warnings'].append('Identificado pela descrição/documento de lançamentos, sem vínculo confirmado. Notas com o mesmo número e fornecedor podem pertencer a contratos diferentes.')
        missing=[n for n in range(1,min(target['total'],360)+1) if n not in by_number]
        target['missing_numbers']=missing
        if search and normalize(search) not in normalize(target['document']+' '+target['supplier']):continue
        result.append(target)
    result.sort(key=lambda g:(g['last_payment'],g['issue_date'] or '',g['key']),reverse=True)
    return dict(groups=result[page*12:(page+1)*12],total_count=len(result),page=page,page_size=12,
                has_more=len(result)>(page+1)*12,all_periods=True,read_only=True)
