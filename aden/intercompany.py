"""Vínculo local entre as partidas de um pagamento de duas empresas."""
import json
from .models import Company, Entry, Workbook
from .domain import br_money, normalize, validate_period
from sqlalchemy import select


def prepare(service, company, plan, period, config, parts):
    if not config:
        return None
    payer = int(config.get('company') or 0)
    payer_plan = int(config.get('plan') or 0)
    if payer == company:
        raise ValueError('A empresa pagadora deve ser diferente da empresa do lançamento.')
    with service.db.Session() as session:
        owner = session.get(Company, payer)
        if not owner or not owner.active:
            raise ValueError('Empresa pagadora indisponível.')
        service._plan(session, payer, payer_plan)
        book = session.get(Workbook, int(config.get('workbook') or 0))
        auto_create = not book and not config.get('workbook') and config.get('auto_create') is True
        if not auto_create and (not book or book.company_id != payer or book.plan_id != payer_plan or book.period != period):
            raise ValueError('Escolha uma planilha da pagadora na mesma competência do pagamento.')
    source_credit = str(config.get('current_credit', '')).strip()
    if any(part['code'] != source_credit for part in parts if part['side'] == 'credit'):
        raise ValueError('O crédito da empresa beneficiária deve usar a conta entre empresas indicada.')
    accounts = {a.code: a for a in service.account_search(payer, payer_plan)}
    result = dict(company=payer, plan=payer_plan, workbook=book.id if book else 0, current_credit=source_credit)
    if auto_create:result['auto_create']=True
    for side in ('debit', 'credit'):
        code = str(config.get(side, '')).strip()
        account = accounts.get(code)
        if not account or not account.active or not account.verified or account.kind != 'analitica':
            raise ValueError(f'A conta {code or "em branco"} da pagadora precisa ser analítica, ativa e confirmada no plano dela.')
        result[side] = code
    return result


def peers(session, source):
    link = json.loads(source.formulas_json or '{}').get('intercompany_link')
    if not link:
        return []
    rows = []
    for identifier, revision in link['rows'].items():
        row = session.get(Entry, int(identifier))
        meta = json.loads(row.formulas_json or '{}') if row else {}
        if not row or row.deleted or row.company_id != link['company'] or row.revision != revision or meta.get('intercompany_source') != source.id:
            raise ValueError('A contrapartida entre empresas foi alterada. Confira os dois lados antes de salvar ou excluir.')
        rows.append(row)
    return rows


def opening_destination(service, counterpart):
    """Resolve a reciprocal link for navigation; never edit the mirrored row."""
    meta=json.loads(counterpart.formulas_json or '{}')
    with service.db.Session() as session:
        source=session.get(Entry,int(meta.get('intercompany_source') or 0))
        if not source or source.deleted or source.company_id!=meta.get('intercompany_source_company'):
            raise ValueError('O pagamento de origem desta contrapartida não está disponível.')
        link=json.loads(source.formulas_json or '{}').get('intercompany_link') or {}
        if link.get('company')!=counterpart.company_id or str(counterpart.id) not in (link.get('rows') or {}):
            raise ValueError('O vínculo desta contrapartida mudou. Confira o pagamento de origem.')
        company=session.get(Company,source.company_id)
        if not company or not company.active:raise ValueError('A empresa do pagamento de origem está indisponível.')
        service._plan(session,source.company_id,source.plan_id)
        return dict(id=source.id,company=source.company_id,plan=source.plan_id,workbook=source.workbook_id,company_name=company.name)


def retire(service, session, rows):
    for row in rows:
        service._audit(session, row, '__deleted__', False, True, 'Atualizar vínculo de pagamento entre empresas')
        row.deleted = True
        row.revision += 1


def create_peer(service, session, source, values, config, total):
    if not config['workbook']:
        books=list(session.scalars(select(Workbook).where(Workbook.company_id==config['company'],Workbook.plan_id==config['plan'],Workbook.period==values['period'],Workbook.mode=='manual')))
        if len(books)>1:raise ValueError('Há mais de uma planilha na pagadora para este mês. Escolha o destino em Ajustar vínculo.')
        book=books[0] if books else Workbook(company_id=config['company'],plan_id=config['plan'],period=values['period'],name='Pagamentos '+values['period'],mode='manual')
        session.add(book);session.flush();config['workbook']=book.id;config.pop('auto_create',None)
    data = dict(values, workbook_id=config['workbook'], group_id=None,
                amount=br_money(total), debit=config['debit'], credit=config['credit'])
    identifier = service.save_entry(config['company'], config['plan'], data,
                                    reason='Contrapartida de pagamento entre empresas', _session=session)
    row = session.get(Entry, identifier)
    row.formulas_json = json.dumps(dict(intercompany_source=source.id,
        intercompany_source_company=source.company_id), ensure_ascii=False)
    session.flush()
    return dict(company=config['company'], rows={str(identifier): row.revision})


def identify(service, company, plan, bank, period):
    """Reuse explicit saved links; otherwise recognize the confirmed BB Empresa Alfa rule."""
    import re
    validate_period(period)
    from .models import Plan
    with service.db.Session() as session:
        rows=session.scalars(select(Entry).where(Entry.company_id==company,Entry.plan_id==plan,Entry.bank_name==bank,Entry.deleted==False).order_by(Entry.id.desc()))
        config=None
        for row in rows:
            meta=json.loads(row.formulas_json or '{}')
            if meta.get('payment_root') and meta.get('intercompany'):
                config=dict(meta['intercompany']);break
        current=session.get(Company,company)
        label=normalize(bank);digits=re.sub(r'\D','',bank)
        if not config and current.external_code=='101' and 'alfa' in label.split() and ('brasil' in label.split() or label.startswith('bb ')) and ('90001' in digits or not digits):
            payers=list(session.scalars(select(Company).where(Company.external_code=='202',Company.active==True)))
            if len(payers)==1:
                eligible=[]
                for target in service.plans(payers[0].id):
                    accounts={a.code:a for a in service.account_search(payers[0].id,target.id)}
                    if all(code in accounts and accounts[code].active and accounts[code].verified and accounts[code].kind=='analitica' for code in ('789','131')):eligible.append(target)
                if len(eligible)==1:config=dict(company=payers[0].id,plan=eligible[0].id,current_credit='786',debit='789',credit='131')
        if not config:
            own_credit='131' if current.external_code=='101' and 'beta' in label.split() and ('brasil' in label.split() or label.startswith('bb ')) else None
            return dict(relation=None,credit=own_credit)
        books=list(session.scalars(select(Workbook).where(Workbook.company_id==config['company'],Workbook.plan_id==config['plan'],Workbook.period==period,Workbook.mode=='manual').order_by(Workbook.id.desc())))
        config['workbook']=books[0].id if len(books)==1 else 0
        config['auto_create']=not books
        return dict(relation=config,credit=config['current_credit'])
