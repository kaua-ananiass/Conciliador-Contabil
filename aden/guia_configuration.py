"""Alterações revisáveis de configurações locais, sem acesso arbitrário ao banco."""
from sqlalchemy import select
from .models import Bank, BankRule, Workbook
from .domain import normalize

KINDS = {'rule_update', 'rule_delete', 'bank', 'bank_update', 'workbook_update'}
RULE_KINDS = {'rule', 'rule_update', 'rule_delete'}
BANK_FIELDS = ('name', 'bank', 'agency', 'number', 'credit', 'active', 'notes')


def snapshot(s, session, row):
    if isinstance(row, BankRule):
        from .models import Supplier
        supplier = session.get(Supplier, row.supplier_id) if row.supplier_id else None
        return dict(contains=row.contains, supplier_name=supplier.name if supplier else '',
                    debit=row.debit, credit=row.credit, active=row.active)
    if isinstance(row, Bank):
        return {key: getattr(row, key) for key in BANK_FIELDS}
    return dict(name=row.name)


def model(kind):
    return BankRule if kind.startswith('rule_') else Bank if kind in ('bank', 'bank_update') else Workbook


def scoped(s, session, c, plan, kind, identifier):
    if type(identifier) is not int or identifier <= 0:
        raise ValueError('Informe o ID existente obtido na consulta de configurações.')
    row = s._scope(session, model(kind), c, identifier)
    if row.plan_id != plan:
        raise ValueError('Configuração de outro plano.')
    return row


def validate_after(s, session, c, plan, kind, data, identifier):
    from .guia import validated, accounts, checked_code
    if kind.startswith('rule_'):
        fields = {key: data[key] for key in ('contains', 'supplier_name', 'debit', 'credit')}
        after = validated(s, c, plan, 'rule', fields, ignore_rule_id=identifier)
        if type(data.get('active')) is not bool:
            raise ValueError('Estado da regra inválido.')
        return {**after, 'active': data['active']}
    if kind in ('bank', 'bank_update'):
        if set(data) != set(BANK_FIELDS) or type(data.get('active')) is not bool:
            raise ValueError('Campos da conta pagadora inválidos.')
        for key in BANK_FIELDS:
            if key != 'active' and (not isinstance(data[key], str) or len(data[key]) > 2000):
                raise ValueError('Texto de conta pagadora inválido.')
        after = {key: value.strip() if isinstance(value, str) else value for key, value in data.items()}
        if not after['name']:
            raise ValueError('Informe o nome da conta pagadora.')
        checked_code(after['credit'], accounts(s, c, plan), optional=True)
        for other in s.banks(c, plan):
            if other.id != identifier and normalize(other.name) == normalize(after['name']):
                raise ValueError('Já existe uma conta pagadora com esse nome. Edite a existente.')
        return after
    if set(data) != {'name'} or not isinstance(data['name'], str) or not data['name'].strip() or len(data['name']) > 200:
        raise ValueError('Informe um nome de planilha válido, de até 200 caracteres.')
    return dict(name=data['name'].strip())


def prepare(s, c, plan, kind, data):
    if not isinstance(data, dict):
        raise ValueError('Dados de configuração inválidos.')
    with s.db.Session() as session:
        if kind == 'bank':
            if set(data) - set(BANK_FIELDS):
                raise ValueError('Campo de conta pagadora não permitido.')
            after = validate_after(s, session, c, plan, kind,
                                   {**dict.fromkeys(BANK_FIELDS, ''), 'active': True, **data}, None)
            return dict(id=None, before=None, after=after)
        allowed = {'id'} if kind == 'rule_delete' else {'id', 'changes'}
        if set(data) != allowed:
            raise ValueError('Informe somente o ID e os campos a alterar.')
        row = scoped(s, session, c, plan, kind, data['id'])
        before = snapshot(s, session, row)
        if kind == 'rule_delete':
            return dict(id=row.id, before=before, after=None)
        changes = data['changes']
        if not isinstance(changes, dict) or not changes or set(changes) - set(before):
            raise ValueError('Campos de configuração não permitidos ou vazios.')
        after = validate_after(s, session, c, plan, kind, {**before, **changes}, row.id)
        if after == before:
            raise ValueError('A configuração já está como solicitado; nenhuma alteração necessária.')
        return dict(id=row.id, before=before, after=after)


def apply(s, session, c, plan, kind, data):
    row = None if kind == 'bank' else scoped(s, session, c, plan, kind, data['id'])
    if row is not None and snapshot(s, session, row) != data['before']:
        raise ValueError('A configuração mudou após a prévia. Prepare a alteração novamente.')
    if kind == 'rule_delete':
        session.delete(row)
        return dict(kind=kind, id=data['id'], deleted=True)
    after = validate_after(s, session, c, plan, kind, data['after'], data['id'])
    if kind == 'bank':
        row = Bank(company_id=c, plan_id=plan)
        session.add(row)
    if isinstance(row, BankRule):
        supplier = s._supplier(session, c, after['supplier_name']) if after['supplier_name'] else None
        row.supplier_id = supplier.id if supplier else None
        for key in ('contains', 'debit', 'credit', 'active'):
            setattr(row, key, after[key])
    else:
        for key, value in after.items():
            setattr(row, key, value)
    session.flush()
    return dict(kind=kind, id=row.id)


def catalog(s, c, plan, args):
    kind = args.get('tipo')
    if kind not in ('regras', 'contas_pagadoras', 'planilhas'):
        raise ValueError('Escolha regras, contas_pagadoras ou planilhas.')
    term = normalize(args.get('pesquisa') or '')
    if kind == 'regras':
        from .guia import rules
        rows = rules(s, c, plan)
    elif kind == 'contas_pagadoras':
        rows = [dict(id=row.id, **{key: getattr(row, key) for key in BANK_FIELDS}) for row in s.banks(c, plan)]
    else:
        rows = [dict(id=row.id, name=row.name, period=row.period, mode=row.mode) for row in s.workbooks(c, plan)]
    rows = [row for row in rows if not term or term in normalize(' '.join(str(v) for v in row.values()))]
    page = args.get('pagina') or 0
    return dict(read_only=True, source='Configurações locais da empresa/plano, incluindo inativas',
                items=rows[page*100:(page+1)*100], total=len(rows), has_more=len(rows)>(page+1)*100,
                instruction='Use os IDs retornados para editar a configuração existente. Não crie uma cópia para substituí-la.')
