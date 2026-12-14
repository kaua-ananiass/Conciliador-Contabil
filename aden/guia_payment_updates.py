"""Reviewable updates to existing local payments, with optimistic locking."""
import copy
import uuid
from .domain import money,parse_date,normalize

FORM_FIELDS={'payment_date','supplier_name','document','description','bank_name','amount','internal_comment','reviewed'}


def prepare(s,c,plan,data):
    from .desktop_api import get_payment
    from .guia import accounts,checked_code
    if not isinstance(data,dict) or set(data)-{'ids','changes'}:raise ValueError('Informe ids dos pagamentos e changes permitidos.')
    ids=data.get('ids');changes=data.get('changes')
    if not isinstance(ids,list) or not 1<=len(ids)<=100 or any(type(i) is not int or i<=0 for i in ids) or len(ids)!=len(set(ids)):raise ValueError('Selecione de 1 a 100 pagamentos existentes, sem repetir IDs.')
    if not isinstance(changes,dict) or not changes or set(changes)-{'form','replace_account','parts'}:raise ValueError('Alteração de pagamento inválida.')
    form=changes.get('form',{})
    if not isinstance(form,dict) or set(form)-FORM_FIELDS:raise ValueError('Campo de pagamento não permitido na alteração.')
    for key,value in form.items():
        if key=='reviewed':
            if type(value) is not bool:raise ValueError('Conferência deve ser verdadeira ou falsa.')
        elif not isinstance(value,str) or len(value)>2000:raise ValueError('Texto da alteração inválido.')
    if 'payment_date' in form and not parse_date(form['payment_date']):raise ValueError('Data de pagamento inválida.')
    replacement=changes.get('replace_account');catalog=accounts(s,c,plan)
    if replacement is not None:
        if not isinstance(replacement,dict) or set(replacement)!={'side','from','to'} or replacement['side'] not in ('debit','credit'):raise ValueError('Informe side, from e to para substituir uma conta.')
        if not isinstance(replacement['from'],str) or not replacement['from'].strip():raise ValueError('Informe a conta anterior que deve ser substituída.')
        checked_code(replacement['to'],catalog)
    if 'parts' in changes and (len(ids)!=1 or replacement is not None):raise ValueError('A edição completa das partidas deve ser feita para um pagamento por proposta.')
    items=[];skipped=[]
    for identifier in ids:
        before=get_payment(s,dict(company=c,plan=plan,id=identifier))
        if not before['editable']:raise ValueError(f'Pagamento {identifier}: grupo sem suporte para edição.')
        if before.get('intercompany'):raise ValueError(f'Pagamento {identifier}: revise o vínculo entre empresas no formulário antes de alterar pela Contia.')
        after=dict(form={**before['form'],**form},parts=copy.deepcopy(before['parts']))
        if replacement:
            matched=[p for p in after['parts'] if p['side']==replacement['side'] and p['code']==replacement['from']]
            if not matched:skipped.append(dict(id=identifier,reason='Não possui a conta de origem no lado indicado.'));continue
            for part in matched:part['code']=replacement['to']
        if 'parts' in changes:after['parts']=copy.deepcopy(changes['parts'])
        validate_after(after,catalog)
        if after['form']==before['form'] and after['parts']==before['parts']:skipped.append(dict(id=identifier,reason='Já está conforme a alteração.'));continue
        if before.get('installment') and (after['form']['document']!=before['form']['document'] or money(after['form']['amount'])!=money(before['form']['amount'])):raise ValueError('Revise o parcelamento no formulário para alterar documento ou valor.')
        items.append(dict(id=identifier,workbook=before['workbook'],revisions=before['revisions'],before=dict(form=before['form'],parts=before['parts']),after=after,installment=before.get('installment'),fiscal_notes=before.get('fiscal_notes',[]) if after['form']['document']==before['form']['document'] else []))
    if not items:raise ValueError('Nenhum pagamento precisa dessa alteração.')
    return dict(items=items,skipped=skipped,count=len(items),changes=changes)


def validate_after(after,catalog):
    from .guia import checked_code
    parts=after['parts'];total=money(after['form']['amount'])
    if total is None or total<=0 or not isinstance(parts,list) or not 2<=len(parts)<=100:raise ValueError('Confira o valor pago e as partidas.')
    if not after['form']['supplier_name'].strip() or not parse_date(after['form']['payment_date']):raise ValueError('Confira fornecedor e data do pagamento.')
    for part in parts:
        if not isinstance(part,dict) or set(part)-{'id','key','side','code','amount','name','document'} or part.get('side') not in ('debit','credit'):raise ValueError('Partida inválida.')
        checked_code(part.get('code'),catalog)
        value=money(part.get('amount'))
        if value is None or value<=0:raise ValueError('Cada partida precisa de valor positivo.')
        if any(not isinstance(part.get(field,''),str) or len(part.get(field,''))>2000 for field in ('name','document')):raise ValueError('Complemento da partida inválido.')
    if any(sum(money(p['amount']) for p in parts if p['side']==side)!=total for side in ('debit','credit')):raise ValueError('Débitos e créditos devem continuar iguais ao valor pago.')


def apply(s,session,c,plan,data,proposal_id):
    from .desktop_api import get_payment,save_payment
    from .guia import accounts
    from .models import Entry
    items=data['items'];catalog=accounts(s,c,plan)
    # Check the whole batch before changing its first entry.
    for item in items:
        current=get_payment(s,dict(company=c,plan=plan,id=item['id']))
        if {str(k):v for k,v in current['revisions'].items()}!={str(k):v for k,v in item['revisions'].items()}:raise ValueError(f"Pagamento {item['id']} mudou após a revisão. Prepare a alteração novamente.")
        validate_after(item['after'],catalog)
    ids=[]
    for item in items:
        anchor=session.get(Entry,item['id'])
        if not anchor or anchor.company_id!=c or anchor.plan_id!=plan or anchor.deleted:raise ValueError('Pagamento indisponível.')
        result=save_payment(s,dict(company=c,plan=plan,id=item['id'],workbook=item['workbook'],period=anchor.period,revisions=item['revisions'],request_id=str(uuid.uuid5(uuid.UUID(proposal_id),str(item['id']))),**item['after'],installment=item.get('installment'),fiscal_notes=item.get('fiscal_notes',[])),_session=session)
        ids.append(result['id'])
    return dict(kind='payment_update',ids=ids,id=ids[0],count=len(ids),skipped=data.get('skipped',[]))
