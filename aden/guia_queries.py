"""Consultas do assistente: operações fechadas, escopo do aplicativo, sem SQL do modelo."""
from datetime import date, timedelta
from .domain import normalize, parse_date
from . import guia

TOOLS = {
    'consultar_configuracoes': {'tipo', 'pesquisa', 'pagina'},
    'consultar_notas': {'numero', 'fornecedor', 'inicio', 'fim', 'tipo', 'pagina'},
    'consultar_fornecedores': {'nome'},
    'consultar_regras': {'fornecedor', 'conta_pagadora'},
    'consultar_contas': {'pesquisa'},
    'consultar_historico': {'fornecedor', 'documento', 'inicio', 'fim', 'origem', 'pagina'},
    'consultar_pagamentos': {'id','competencia','planilha','conta_pagadora','fornecedor','documento','conta','lado','pagina'},
}

def query(s, p, c, plan, company):
    from . import fiscal, alterdata
    from .desktop_api import profile, plain
    name = p.get('tool'); args = p.get('arguments') or {}
    if name not in TOOLS or not isinstance(args, dict) or set(args) - TOOLS[name]:
        raise ValueError('Consulta do assistente não permitida.')
    for key, value in args.items():
        if key == 'id':
            if value is not None and (type(value) is not int or value<=0):raise ValueError('ID de pagamento inválido.')
        elif key == 'pagina':
            if value is not None and (type(value) is not int or not 0 <= value <= 1000):
                raise ValueError('Página inválida.')
        elif value is not None and (not isinstance(value, str) or len(value) > 150):
            raise ValueError('Filtro inválido ou muito extenso.')
    val = lambda key: str(args.get(key) or '').strip()
    base = dict(company_id=c, company_code=company.external_code, plan=plan, read_only=True)
    if name == 'consultar_configuracoes':
        from .guia_configuration import catalog
        return {**base, **catalog(s,c,plan,args)}
    def connection(kind):
        supplied = (p.get('connections') or {}).get(kind) or {}
        password = supplied.get('password')
        if not isinstance(password, str) or not password:
            raise ValueError(f'Conecte o banco {kind} nas Configurações nesta sessão. Não informe a senha no chat.')
        settings = {k:v for k,v in (supplied.get('settings') or profile(s.db,kind)).items() if k in ('host','port','dbname','user','sslmode')}
        return settings, password
    def period():
        start, end = val('inicio'), val('fim')
        if not start and not end:
            end = date.today().isoformat(); start = (date.today()-timedelta(days=365)).isoformat()
        begin, finish = fiscal.fiscal_period(start, end)
        if (finish-begin).days > 366: raise ValueError('Consulte até um ano por vez; continue por períodos.')
        return begin.isoformat(), finish.isoformat()
    if name=='consultar_pagamentos':
        import json
        from .desktop_api import get_payment
        from .domain import validate_period
        if val('competencia'):validate_period(val('competencia'))
        if val('lado') and val('lado') not in ('debit','credit'):raise ValueError('Lado da partida inválido.')
        if not any(args.get(key) for key in ('id','competencia','planilha','conta_pagadora','fornecedor','documento','conta')):raise ValueError('Informe pelo menos um filtro para localizar pagamentos existentes.')
        books={book.id:book for book in s.workbooks(c,plan)};matches=[];unavailable=[];seen=set()
        for entry in s.entries(c):
            if entry.plan_id!=plan:continue
            metadata=json.loads(entry.formulas_json or '{}')
            if metadata.get('payment_v1') and not metadata.get('payment_root'):continue
            if not metadata.get('payment_v1') and metadata.get('split_role') in ('principal','charge'):continue
            if args.get('id') and entry.id!=args['id']:continue
            if val('competencia') and entry.period!=val('competencia'):continue
            if val('planilha') and normalize(books.get(entry.workbook_id).name if books.get(entry.workbook_id) else '')!=normalize(val('planilha')):continue
            if val('conta_pagadora') and normalize(entry.bank_name)!=normalize(val('conta_pagadora')):continue
            if val('fornecedor') and not all(term in normalize(entry.supplier_name) for term in normalize(val('fornecedor')).split()):continue
            try:payment=get_payment(s,dict(company=c,plan=plan,id=entry.id))
            except ValueError as error:unavailable.append(dict(id=entry.id,reason=str(error)));continue
            if payment['id'] in seen:continue
            seen.add(payment['id'])
            if val('documento') and normalize(payment['form']['document'])!=normalize(val('documento')):continue
            if val('conta') and not any(part['code']==val('conta') and (not val('lado') or part['side']==val('lado')) for part in payment['parts']):continue
            matches.append({**payment,'period':entry.period,'workbook_name':books[entry.workbook_id].name if entry.workbook_id in books else ''})
        page=args.get('pagina') or 0
        return {**base,'source':'Pagamentos locais existentes, inclusive múltiplos e grupos antigos','payments':matches[page*100:(page+1)*100],'total':len(matches),'has_more':len(matches)>(page+1)*100,'unavailable':unavailable[:30],'instruction':'Use os IDs retornados em uma proposta payment_update. A consulta não alterou pagamentos.'}
    if name == 'consultar_notas':
        kind = val('tipo') or 'incoming'
        if kind not in ('incoming','outgoing','all'): raise ValueError('Tipo de nota inválido.')
        if not val('numero') and not val('fornecedor') and not val('inicio'):
            raise ValueError('Informe número da nota, fornecedor ou intervalo de datas.')
        start, end = ('','') if not val('inicio') and not val('fim') else period()
        result = fiscal.find_fiscal_notes(*connection('fiscal'), company.external_code, val('numero'), company.tax_id,
            supplier_name=val('fornecedor') or None, offset=(args.get('pagina') or 0)*100,
            direction=kind, date_start=start, date_end=end)
        return plain({**result, **base, 'source':'Fiscal Alterdata'})
    if name == 'consultar_fornecedores':
        result = fiscal.fiscal_supplier_catalog(*connection('fiscal'), company.external_code, company.tax_id)
        matches = fiscal.similar_suppliers(val('nome'), [(r['code'],r['name'],r['tax_id']) for r in result['suppliers']])
        return {**base, 'source':'Fornecedores com notas de entrada no Fiscal', 'suppliers':matches[:20], 'total':len(matches), 'truncated':result.get('truncated',False), 'warnings':result.get('warnings',[])}
    if name == 'consultar_regras':
        supplier, bank = normalize(val('fornecedor')), normalize(val('conta_pagadora'))
        if not supplier and not bank: raise ValueError('Informe fornecedor ou conta pagadora para identificar a regra.')
        rows=[]
        for rule in guia.rules(s,c,plan):
            if not rule['active']: continue
            target, account = normalize(rule['supplier_name']), normalize(rule['contains'])
            if target and (not supplier or target != supplier):
                if not supplier or not fiscal.similar_suppliers(supplier,[(str(rule['id']),rule['supplier_name'],'')]):continue
            if account and (not bank or account not in bank): continue
            rows.append(rule)
        return {**base, 'source':'Regras locais da empresa e plano atuais', 'rules':rows[:30], 'requires_confirmation':True,
            'instruction':'Apresente as regras encontradas e pergunte se o usuário quer usá-las. Não gere proposta com elas antes da confirmação.'}
    if name == 'consultar_contas':
        term=normalize(val('pesquisa'))
        if not term: raise ValueError('Informe código ou descrição da conta.')
        rows=[dict(code=a.code,description=a.description) for a in guia.accounts(s,c,plan).values() if term in normalize(a.code+' '+a.description)]
        return {**base,'source':'Plano de contas confirmado desta empresa','accounts':rows[:40],'total':len(rows)}
    if name == 'consultar_historico':
        source=val('origem') or 'local'
        if source not in ('local','contabil'): raise ValueError('Origem inválida.')
        if not val('fornecedor') and not val('documento'): raise ValueError('Informe fornecedor ou documento para consultar o histórico.')
        start,end=period(); page=args.get('pagina') or 0
        if source == 'contabil':
            result=alterdata.read_company_history(*connection('contabil'),company.external_code,start,end,
                document=val('documento'), supplier_name=val('fornecedor'), limit=100,offset=page*100)
            if company.tax_id and ''.join(filter(str.isdigit,str(result.get('tax_id','')))) != ''.join(filter(str.isdigit,company.tax_id)):
                raise ValueError('O CNPJ do Contábil é diferente da empresa selecionada.')
            return plain({**base,'source':result['source_table'],'movements':result['movements'],'has_more':result.get('has_more',False),'inicio':start,'fim':end})
        terms=normalize(val('fornecedor')).split(); doc=normalize(val('documento')); rows=[]
        for e in s.entries(c):
            if e.plan_id != plan or not e.payment_date or not start <= e.payment_date.isoformat() <= end:continue
            if doc and normalize(e.document) != doc:continue
            if terms and not all(t in normalize(e.supplier_name+' '+e.history) for t in terms):continue
            rows.append(dict(id=e.id,date=e.payment_date.isoformat(),supplier=e.supplier_name,document=e.document,
                amount_cents=e.amount_cents,debit=e.debit,credit=e.credit,bank=e.bank_name,description=e.description))
        return {**base,'source':'Todos os lançamentos locais da empresa/plano, filtrados por período', 'entries':rows[page*100:(page+1)*100], 'total':len(rows),'has_more':len(rows)>(page+1)*100,'inicio':start,'fim':end}
