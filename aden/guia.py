"""Propostas locais do Guia: escopo, validação e aplicação atômica e idempotente."""
import json
import uuid
from datetime import date,datetime
from sqlalchemy import select
from .models import Account,BankRule,Entry,GuiaProposal,Workbook
from .domain import br_money,money,normalize,parse_date,text,validate_period


def accounts(s,c,plan):
    return {a.code:a for a in s.account_search(c,plan) if a.active and a.verified and a.kind=='analitica'}


def checked_code(value,catalog,optional=False):
    code=text(value)
    if not code and optional:return ''
    if code not in catalog:raise ValueError(f'A conta {code or "em branco"} precisa ser analítica, ativa e confirmada no plano desta empresa.')
    return code


def clean_string(data,key,required=False,limit=500):
    value=data.get(key,'')
    if not isinstance(value,str) or len(value)>limit:raise ValueError(f'{key}: texto inválido ou muito extenso.')
    value=value.strip()
    if required and not value:raise ValueError(f'Informe {key} antes de preparar a proposta.')
    return value


def validated(s,c,plan,kind,data,ignore_rule_id=None):
    if not isinstance(data,dict):raise ValueError('Dados da proposta inválidos.')
    from .guia_configuration import KINDS,prepare as prepare_configuration
    if kind in KINDS:return prepare_configuration(s,c,plan,kind,data)
    catalog=accounts(s,c,plan)
    if kind=='payment_update':
        from .guia_payment_updates import prepare as prepare_updates
        return prepare_updates(s,c,plan,data)
    if kind=='payment':
        if set(data)-{'payment_date','period','supplier_name','document','description','bank_name','amount','parts'}:
            raise ValueError('A proposta contém campos de pagamento não permitidos.')
        day=parse_date(clean_string(data,'payment_date',True))
        if not day:raise ValueError('Informe uma data de pagamento válida.')
        period=clean_string(data,'period') or day.strftime('%Y-%m');validate_period(period)
        amount=money(data.get('amount'))
        if amount is None or amount<=0:raise ValueError('O valor total deve ser positivo.')
        parts=data.get('parts')
        if not isinstance(parts,list) or not 2<=len(parts)<=100:raise ValueError('Prepare de 2 a 100 partidas de débito e crédito.')
        result=[]
        for part in parts:
            if not isinstance(part,dict) or set(part)-{'side','code','amount','name','document'}:raise ValueError('Partida inválida.')
            if part.get('side') not in ('debit','credit'):raise ValueError('Informe débito ou crédito em cada partida.')
            value=money(part.get('amount'))
            if value is None or value<=0:raise ValueError('Toda partida precisa de valor positivo.')
            result.append(dict(side=part['side'],code=checked_code(part.get('code'),catalog),amount=br_money(value),name=clean_string(part,'name'),document=clean_string(part,'document')))
        if any(sum(money(p['amount']) for p in result if p['side']==side)!=amount for side in ('debit','credit')):
            raise ValueError('Os débitos e os créditos devem fechar exatamente com o valor pago.')
        bank=clean_string(data,'bank_name',True)
        from .intercompany import identify
        if identify(s,c,plan,bank,period).get('relation'):
            raise ValueError('Foi identificado pagamento entre empresas. Use o formulário de pagamento para revisar a contrapartida nas duas empresas.')
        return dict(period=period,form=dict(payment_date=day.isoformat(),supplier_name=clean_string(data,'supplier_name',True),document=clean_string(data,'document'),description=clean_string(data,'description'),bank_name=bank,amount=br_money(amount),reviewed=False,internal_comment='Preparado com a Contia; aplicado após revisão.'),parts=result)
    if kind=='rule':
        if set(data)-{'contains','supplier_name','debit','credit'}:raise ValueError('A proposta contém campos de regra não permitidos.')
        result={k:clean_string(data,k) for k in ('contains','supplier_name','debit','credit')}
        if not normalize(result['contains']) and not normalize(result['supplier_name']):raise ValueError('A regra precisa de conta pagadora e/ou fornecedor como condição.')
        if not result['debit'] and not result['credit']:raise ValueError('A regra precisa preencher débito e/ou crédito.')
        for side in ('debit','credit'):result[side]=checked_code(result[side],catalog,optional=True)
        with s.db.Session() as session:
            supplier=s._supplier(session,c,result['supplier_name'],False) if result['supplier_name'] else None
            if result['supplier_name'] and supplier and not supplier.active:raise ValueError('O fornecedor da regra está inativo.')
            for rule in s.bank_rules(c,plan):
                if rule.id==ignore_rule_id:continue
                if (not result['supplier_name'] and not rule.supplier_id or supplier and rule.supplier_id==supplier.id) and normalize(rule.contains)==normalize(result['contains']):
                    raise ValueError('Já existe uma regra para essa conta pagadora/fornecedor. Revise a regra existente antes de criar outra.')
        return result
    raise ValueError('A Contia pode preparar pagamentos, alterações de pagamentos existentes e regras.')


def rules(s,c,plan):
    with s.db.Session() as session:
        rows=[]
        for rule in s.bank_rules(c,plan):
            supplier=None
            if rule.supplier_id:
                from .models import Supplier
                supplier=s._scope(session,Supplier,c,rule.supplier_id)
            rows.append(dict(id=rule.id,contains=rule.contains,supplier_name=supplier.name if supplier else '',debit=rule.debit,credit=rule.credit,active=rule.active))
        return rows


def context(s,c,plan,company):
    catalog=list(accounts(s,c,plan).values())
    entries=[e for e in s.entries(c) if e.plan_id==plan and (not json.loads(e.formulas_json or '{}').get('payment_v1') or json.loads(e.formulas_json or '{}').get('payment_root'))]
    return dict(today=date.today().isoformat(),company=dict(id=c,name=company.name,external_code=company.external_code,tax_id=company.tax_id),plan=plan,
        bank_accounts=[dict(name=b.name,bank=b.bank,agency=b.agency,number=b.number,credit=b.credit) for b in s.banks(c,plan) if b.active][:100],
        accounts=[dict(code=a.code,description=a.description[:90]) for a in catalog[:1200]],accounts_total=len(catalog),accounts_truncated=len(catalog)>1200,
        rules=rules(s,c,plan)[:100],workbooks=[dict(id=w.id,name=w.name,period=w.period,mode=w.mode) for w in s.workbooks(c,plan)[:60]],
        recent_payments=[dict(date=e.payment_date.isoformat() if e.payment_date else '',supplier=e.supplier_name,document=e.document,bank=e.bank_name,debit=e.debit,credit=e.credit) for e in entries[-25:]],recent_payments_limit=25,local_entries_total=len(entries))


def prepare(s,p,c,plan):
    raw=p.get('response','')
    if not isinstance(raw,str) or len(raw)>100000:raise ValueError('Resposta do Guia inválida ou extensa demais.')
    clean=raw.strip()
    if clean.startswith('```'):clean=clean.split('\n',1)[-1].rsplit('```',1)[0].strip()
    try:answer=json.loads(clean)
    except ValueError:return dict(message=raw,proposals=[],errors=['Nenhuma ação foi preparada: a resposta não trouxe propostas estruturadas.'])
    if not isinstance(answer,dict) or not isinstance(answer.get('message'),str):raise ValueError('A resposta do Guia precisa conter uma mensagem.')
    actions=answer.get('actions',[])
    if p.get('rules_only') is True and isinstance(actions,list):
        from .guia_configuration import RULE_KINDS
        if any(not isinstance(action,dict) or action.get('kind') not in RULE_KINDS for action in actions):
            raise ValueError('Nesta tela a Contia pode gerenciar somente regras de preenchimento.')
    if not isinstance(actions,list) or len(actions)>5:raise ValueError('Peça no máximo cinco propostas por vez.')
    prepared=[];errors=[]
    candidates={r['id']:r for r in rules(s,c,plan) if r['active']}
    decision=p.get('rule_decision') or {}
    accepted={n for n in decision.get('ids',[]) if type(n) is int and n in candidates} if isinstance(decision,dict) and isinstance(decision.get('use'),bool) and isinstance(decision.get('ids'),list) else set()
    choices={} if accepted else {r['id']:candidates[r['id']] for r in p.get('rule_choices',[]) if isinstance(r,dict) and r.get('id') in candidates}
    blocked=False
    for action in actions:
        try:
            if not isinstance(action,dict) or set(action)-{'kind','data'}:raise ValueError('Formato de ação não permitido.')
            kind=action.get('kind');data=validated(s,c,plan,kind,action.get('data'))
            if kind=='payment':
                if choices:
                    blocked=True;continue
                form=data['form'];supplier=normalize(form['supplier_name']);bank=normalize(form['bank_name'])
                matching=[r for r in candidates.values() if (not r['supplier_name'] or normalize(r['supplier_name'])==supplier) and (not r['contains'] or normalize(r['contains']) in bank)]
                unanswered=[] if any(r['id'] in accepted for r in matching) else matching
                if unanswered:
                    choices.update({r['id']:r for r in unanswered});blocked=True;continue
            identifier=str(uuid.uuid4())
            with s.db.Session.begin() as session:
                session.add(GuiaProposal(id=identifier,company_id=c,plan_id=plan,kind=kind,payload_json=json.dumps(data,ensure_ascii=False),created_by=s.user))
            prepared.append(dict(id=identifier,kind=kind,data=data,status='pending'))
        except (ValueError,TypeError,KeyError) as error:errors.append(str(error))
    message=answer['message'][:20000]
    if blocked:
        # Perguntar antes da proposta; autorização vem do clique do usuário, nunca do modelo.
        message='Encontrei regras desta empresa que podem preencher as contas. Quer usar alguma delas neste lançamento? Você também pode continuar sem regra.'
    elif prepared and all(proposal['kind']!='payment' for proposal in prepared):
        choices={}  # Gerenciar regras não é escolher uma regra para um novo pagamento.
    return dict(message=message,proposals=prepared,errors=errors,rule_choices=list(choices.values()))


def apply(s,p,c,plan):
    from .desktop_api import save_payment
    with s.db.Session.begin() as session:
        session.connection().exec_driver_sql('BEGIN IMMEDIATE')
        proposal=session.get(GuiaProposal,text(p.get('proposal_id')))
        if not proposal or proposal.company_id!=c or proposal.plan_id!=plan:raise ValueError('Proposta não pertence à empresa e ao plano selecionados.')
        from .guia_configuration import KINDS,RULE_KINDS,apply as apply_configuration
        if p.get('rules_only') is True and proposal.kind not in RULE_KINDS:raise ValueError('Esta tela permite apenas regras de preenchimento.')
        if proposal.status=='applied':return {**json.loads(proposal.result_json),'replayed':True}
        if proposal.status!='pending':raise ValueError('Esta proposta foi descartada.')
        data=json.loads(proposal.payload_json)
        if proposal.kind=='payment':
            # Revalidate after review: account status may have changed in another window.
            source={**data['form'],'period':data['period'],'parts':data['parts']};source.pop('reviewed',None);source.pop('internal_comment',None)
            validated(s,c,plan,'payment',source)
            book=s._entry_workbook(session,c,plan,data['period'])
            result=save_payment(s,dict(company=c,plan=plan,workbook=book.id,request_id=proposal.id,**data),_session=session)
            result.update(kind='payment',workbook=book.id,period=data['period'])
        elif proposal.kind=='payment_update':
            from .guia_payment_updates import apply as apply_updates
            result=apply_updates(s,session,c,plan,data,proposal.id)
        elif proposal.kind in KINDS:
            result=apply_configuration(s,session,c,plan,proposal.kind,data)
        elif proposal.kind=='rule':
            data=validated(s,c,plan,'rule',data)
            supplier=s._supplier(session,c,data['supplier_name']) if data['supplier_name'] else None
            rule=BankRule(company_id=c,plan_id=plan,contains=data['contains'],supplier_id=supplier.id if supplier else None,debit=data['debit'],credit=data['credit'],active=True)
            session.add(rule);session.flush();result=dict(kind='rule',id=rule.id)
        else:raise ValueError('Ação da Contia não implementada.')
        result.update(company=c,plan=plan)
        proposal.status='applied';proposal.applied_at=datetime.now();proposal.result_json=json.dumps(result)
        return result


def manage_rule(s,action,p,c,plan):
    identifier=p.get('id')
    identifier=int(identifier) if identifier is not None else None
    if identifier is not None and identifier<=0:raise ValueError('Identificador de regra inválido.')
    with s.db.Session.begin() as session:
        session.connection().exec_driver_sql('BEGIN IMMEDIATE')
        s._plan(session,c,plan)
        row=s._scope(session,BankRule,c,identifier) if identifier else None
        if row and row.plan_id!=plan:raise ValueError('Regra de outro plano.')
        if action=='guia_rule_delete':
            if row is None:raise ValueError('Escolha uma regra para excluir.')
            session.delete(row);return dict(deleted=True,id=identifier)
        if action=='guia_rule_toggle':
            if row is None:raise ValueError('Escolha uma regra para alterar.')
            if not isinstance(p.get('active'),bool):raise ValueError('Estado da regra inválido.')
            if p['active']:
                catalog=accounts(s,c,plan)
                for side in ('debit','credit'):checked_code(getattr(row,side),catalog,optional=True)
            row.active=p['active'];return dict(id=row.id,active=row.active)
        data=validated(s,c,plan,'rule',p.get('data'),ignore_rule_id=identifier)
        supplier=s._supplier(session,c,data['supplier_name']) if data['supplier_name'] else None
        if row is None:row=BankRule(company_id=c,plan_id=plan,active=True)
        row.contains=data['contains'];row.supplier_id=supplier.id if supplier else None
        row.debit=data['debit'];row.credit=data['credit'];session.add(row);session.flush()
        return dict(id=row.id,active=row.active,kind='rule',company=c,plan=plan)


def dispatch(s,action,p,c,plan,company):
    if action in ('guia_rule_save','guia_rule_toggle','guia_rule_delete'):return manage_rule(s,action,p,c,plan)
    if action=='guia_context':return context(s,c,plan,company)
    if action=='guia_prepare':return prepare(s,p,c,plan)
    if action=='guia_apply':return apply(s,p,c,plan)
    if action=='guia_rules':return rules(s,c,plan)
    if action=='guia_rule_values':
        result=s.rule_accounts(c,plan,text(p.get('bank_name')),text(p.get('supplier_name')))
        valid=accounts(s,c,plan)
        result['values']={side:code for side,code in result['values'].items() if code in valid}
        return result
    with s.db.Session.begin() as session:
        row=session.get(GuiaProposal,text(p.get('proposal_id')))
        if not row or row.company_id!=c or row.plan_id!=plan:raise ValueError('Proposta não pertence à empresa e ao plano selecionados.')
        if row.status!='pending':raise ValueError('Só é possível descartar propostas pendentes.')
        row.status='dismissed';return dict(dismissed=True)
