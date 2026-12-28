import getpass,json,uuid,shutil
from contextlib import nullcontext
from collections import Counter
from datetime import datetime,date
from difflib import SequenceMatcher
from pathlib import Path
from sqlalchemy import select,func
from .models import Company,Plan,Account,Supplier,Alias,Bank,Entry,Rule,Decision,ImportBatch,Workbook,BankRule,Installment
from .domain import normalize,text,money,parse_date,validate_period,operation_type,compose_history,br_money
from .excel_io import read_ledger,write_ledger,read_catalog,compact_ledger_rows,group_ledger_rows
from .parcelamentos import InstallmentsMixin,document_matches
from .history_suggestions import HistorySuggestionsMixin
from .installment_sync import InstallmentSyncMixin

EDITABLE={'payment_date','supplier_name','description','history','document','amount_cents','bank_name','debit','credit','operation','group_id','reviewed','period','installment_id'}

class Service(InstallmentsMixin,HistorySuggestionsMixin,InstallmentSyncMixin):
    def __init__(self,db):self.db=db;self.user=getpass.getuser()

    def _scope(self,session,model,company_id,identifier):
        value=session.scalar(select(model).where(model.id==identifier,model.company_id==company_id))
        if not value:raise ValueError('Registro não pertence à empresa selecionada.')
        return value

    def companies(self):
        with self.db.Session() as s:return list(s.scalars(select(Company).order_by(Company.name)))

    def create_company(self,name,tax_id='',seed_rules=True):
        if not name.strip():raise ValueError('Informe a razão social.')
        with self.db.Session.begin() as s:
            c=Company(name=name.strip(),tax_id=tax_id.strip());s.add(c);s.flush()
            p=Plan(company_id=c.id,name='Plano a confirmar');s.add(p);s.flush()
            if seed_rules:
                for term,code in (('Empresa Alfa','786'),('Empresa Beta','131')):s.add(BankRule(company_id=c.id,plan_id=p.id,contains=term,debit=code))
            return c.id

    def plans(self,company):
        with self.db.Session() as s:return list(s.scalars(select(Plan).where(Plan.company_id==company).order_by(Plan.id)))

    def add_plan(self,company,name):
        with self.db.Session.begin() as s:
            p=Plan(company_id=company,name=name.strip());s.add(p);s.flush()
            for term,code in (('Empresa Alfa','786'),('Empresa Beta','131')):s.add(BankRule(company_id=company,plan_id=p.id,contains=term,debit=code))
            return p.id

    def _plan(self,s,company,plan):return self._scope(s,Plan,company,plan)

    def workbooks(self,company,plan,period=None):
        with self.db.Session() as s:
            q=select(Workbook).where(Workbook.company_id==company,Workbook.plan_id==plan,Workbook.mode!='excluded')
            if period:q=q.where(Workbook.period==period)
            return list(s.scalars(q.order_by(Workbook.period.desc(),Workbook.id.desc())))

    def create_workbook(self,company,plan,name,period,mode='manual'):
        if not text(name):raise ValueError('Dê um nome à nova planilha.')
        validate_period(period)
        with self.db.Session.begin() as s:
            self._plan(s,company,plan);w=Workbook(company_id=company,plan_id=plan,name=text(name),period=period,mode=mode);s.add(w);s.flush();return w.id

    def _entry_workbook(self,s,company,plan,period,identifier=None):
        if identifier is not None:
            w=self._scope(s,Workbook,company,identifier)
            if w.plan_id!=plan or w.period!=period:raise ValueError('A planilha pertence a outro plano ou competência.')
            return w
        w=s.scalar(select(Workbook).where(Workbook.company_id==company,Workbook.plan_id==plan,Workbook.period==period,Workbook.mode=='manual').order_by(Workbook.id))
        if not w:w=Workbook(company_id=company,plan_id=plan,period=period,name='Lançamentos '+period,mode='manual');s.add(w);s.flush()
        return w

    def _supplier(self,s,company,name,create=True):
        if not text(name):return None
        a=s.scalar(select(Alias).where(Alias.company_id==company,Alias.normalized==normalize(name)))
        if a:return self._scope(s,Supplier,company,a.supplier_id)
        if not create:return None
        supplier=Supplier(company_id=company,name=text(name),original_name=text(name));s.add(supplier);s.flush()
        s.add(Alias(company_id=company,supplier_id=supplier.id,name=text(name),normalized=normalize(name)))
        return supplier

    def supplier_search(self,company,query=''):
        n=normalize(query)
        with self.db.Session() as s:
            all_items=list(s.scalars(select(Supplier).where(Supplier.company_id==company).order_by(Supplier.name)))
            aliases=list(s.scalars(select(Alias).where(Alias.company_id==company)))
            matched={a.supplier_id for a in aliases if n in a.normalized}
            return [x for x in all_items if not n or n in normalize(x.name) or n in normalize(x.tax_id) or x.id in matched]

    def save_supplier(self,company,name,aliases='',tax_id='',notes='',supplier_id=None,active=True):
        with self.db.Session.begin() as s:
            supplier=self._scope(s,Supplier,company,supplier_id) if supplier_id else self._supplier(s,company,name)
            if supplier is None:raise ValueError('Informe o fornecedor.')
            supplier.name=text(name);supplier.tax_id=text(tax_id);supplier.notes=notes;supplier.active=active
            for value in [name]+aliases.split('\n'):
                if not text(value):continue
                existing=s.scalar(select(Alias).where(Alias.company_id==company,Alias.normalized==normalize(value)))
                if existing and existing.supplier_id!=supplier.id:raise ValueError(f'O nome {value} já pertence a outro fornecedor. Confira antes de unificar.')
                if not existing:s.add(Alias(company_id=company,supplier_id=supplier.id,name=text(value),normalized=normalize(value)))
            return supplier.id

    def supplier_history(self,company,supplier_id):
        with self.db.Session() as s:
            self._scope(s,Supplier,company,supplier_id)
            return list(s.scalars(select(Entry).where(Entry.company_id==company,Entry.supplier_id==supplier_id,Entry.deleted==False).order_by(Entry.payment_date.desc())))

    def account_search(self,company,plan,query=''):
        n=normalize(query)
        with self.db.Session() as s:
            self._plan(s,company,plan)
            rows=list(s.scalars(select(Account).where(Account.company_id==company,Account.plan_id==plan).order_by(Account.favorite.desc(),Account.last_used.desc(),Account.code)))
            return [a for a in rows if not n or n in normalize(a.code) or n in a.search_text or n in normalize(a.classification)]

    def save_account(self,company,plan,data):
        if not text(data.get('code')):raise ValueError('Informe o código reduzido.')
        with self.db.Session.begin() as s:
            self._plan(s,company,plan)
            a=s.scalar(select(Account).where(Account.company_id==company,Account.plan_id==plan,Account.code==text(data['code'])))
            if a is None:a=Account(company_id=company,plan_id=plan,code=text(data['code']));s.add(a)
            for field in ('description','classification','nature','kind','active','favorite'): 
                if field in data:setattr(a,field,data[field])
            a.search_text=normalize(a.description);a.origin='manual';a.verified=bool(a.description.strip());s.flush();return a.id

    def import_accounts(self,company,plan,path):
        rows=read_catalog(path);self.db.backup('antes_plano')
        changes=[]
        with self.db.Session.begin() as s:
            p=self._plan(s,company,plan)
            for item in rows:
                old=s.scalar(select(Account).where(Account.company_id==company,Account.plan_id==plan,Account.code==item['code']))
                if old is None:old=Account(company_id=company,plan_id=plan,code=item['code']);s.add(old);changes.append(f"Nova conta {item['code']}")
                elif old.description and normalize(old.description)!=normalize(item['description']):
                    changes.append(f"Descrição alterada: {item['code']}. Regras relacionadas desativadas para revisão.")
                    for rule in s.scalars(select(Rule).where(Rule.company_id==company,Rule.plan_id==plan)):
                        if old.code in (rule.debit,rule.credit):rule.active=False
                for key,value in item.items():setattr(old,key,value)
                old.search_text=normalize(old.description);old.verified=bool(old.description);old.origin=Path(path).name
            p.synced_at=datetime.now()
        return {'count':len(rows),'changes':changes}

    def banks(self,company,plan):
        with self.db.Session() as s:return list(s.scalars(select(Bank).where(Bank.company_id==company,Bank.plan_id==plan).order_by(Bank.name)))

    def sync_alterdata(self,company,plan,bundle,*,backup=True):
        if not bundle.get('read_only') or not bundle.get('accounts'):raise ValueError('Leitura do plano não validada.')
        if backup:self.db.backup('antes_sincronizacao_alterdata')
        with self.db.Session.begin() as s:
            c=s.get(Company,company);p=self._plan(s,company,plan)
            if c.external_code and c.external_code!=bundle['external_company']:raise ValueError('A empresa local está vinculada a outro código do Alterdata.')
            digits=lambda value:''.join(x for x in value or '' if x.isdigit())
            if c.tax_id and digits(c.tax_id)!=digits(bundle['tax_id']):raise ValueError('O CNPJ da empresa é diferente. Não foi feita a importação.')
            if not c.external_code and normalize(c.name)!=normalize(bundle['company_name']):raise ValueError('O nome da empresa local não corresponde ao Alterdata. Confira o código da empresa.')
            if p.external_id and p.external_id!=bundle['external_plan']:raise ValueError('Este plano local já está vinculado a outro plano do Alterdata.')
            c.external_code=bundle['external_company'];c.tax_id=bundle['tax_id'];p.external_id=bundle['external_plan'];p.name=bundle['plan_name'];p.synced_at=datetime.now()
            seen=set()
            for item in bundle['accounts']:
                code=text(item['code'])
                if not code or code in seen:raise ValueError('Chamada vazia ou duplicada no plano.')
                seen.add(code);a=s.scalar(select(Account).where(Account.company_id==company,Account.plan_id==plan,Account.code==code))
                if a is None:a=Account(company_id=company,plan_id=plan,code=code);s.add(a)
                elif a.verified and normalize(a.description)!=normalize(item['description']):
                    for rule in s.scalars(select(Rule).where(Rule.company_id==company,Rule.plan_id==plan,Rule.active==True)):
                        if code in (rule.debit,rule.credit):rule.active=False
                for key in ('description','classification','nature','kind','cost_center','external_id','source_json','active'):setattr(a,key,item[key])
                a.search_text=normalize(a.description);a.verified=bool(a.description);a.origin='Alterdata PostgreSQL'
            for a in s.scalars(select(Account).where(Account.company_id==company,Account.plan_id==plan,Account.origin=='Alterdata PostgreSQL')):
                if a.code not in seen:a.active=False
        return len(seen)

    def save_bank(self,company,plan,data,bank_id=None):
        if not text(data.get('name')):raise ValueError('Informe o nome usado na planilha.')
        with self.db.Session.begin() as s:
            self._plan(s,company,plan)
            b=self._scope(s,Bank,company,bank_id) if bank_id else s.scalar(select(Bank).where(Bank.company_id==company,Bank.plan_id==plan,Bank.name==data['name']))
            if b is None:b=Bank(company_id=company,plan_id=plan,name=data['name']);s.add(b)
            if b.plan_id!=plan:raise ValueError('Banco de outro plano de contas.')
            for field in ('name','bank','agency','number','credit','active','notes'):
                if field in data:setattr(b,field,data[field])
            return b.id

    def entries(self,company,period=None,search='',status=None,workbook_id=None):
        with self.db.Session() as s:
            q=select(Entry).where(Entry.company_id==company,Entry.deleted==False)
            if period:q=q.where(Entry.period==period)
            if workbook_id is not None:q=q.where(Entry.workbook_id==workbook_id)
            rows=list(s.scalars(q.order_by(Entry.id)))
        anchors={}
        for e in rows:
            if json.loads(e.formulas_json or '{}').get('split_role') and e.group_id:anchors[e.group_id]=min(anchors.get(e.group_id,e.id),e.id)
        rows.sort(key=lambda e:(anchors.get(e.group_id,e.id),{'total':0,'principal':1,'charge':2}.get(json.loads(e.formulas_json or '{}').get('split_role'),0),e.id))
        rows=group_ledger_rows(rows)
        n=normalize(search)
        return [e for e in rows if not n or n in normalize(' '.join(str(getattr(e,k) or '') for k in ('supplier_name','document','description','bank_name','debit','credit','group_id')))]

    def _deletion_targets(self,s,company,plan,workbook_id,entry_ids):
        self._plan(s,company,plan)
        book=self._scope(s,Workbook,company,workbook_id)
        if book.plan_id!=plan:raise ValueError('A planilha pertence a outro plano.')
        rows={}
        for identifier in set(entry_ids):
            e=self._scope(s,Entry,company,identifier)
            if e.plan_id!=plan or e.workbook_id!=workbook_id:raise ValueError('A seleção contém lançamento de outra planilha.')
            if e.deleted:raise ValueError('A seleção mudou. Atualize a tabela e tente novamente.')
            rows[e.id]=e
        groups={e.group_id for e in rows.values() if e.group_id}
        if groups:
            for e in s.scalars(select(Entry).where(Entry.company_id==company,Entry.group_id.in_(groups),Entry.deleted==False)):
                if e.plan_id!=plan or e.workbook_id!=workbook_id:raise ValueError('O desdobramento inclui outra planilha. Revise o vínculo antes de excluir.')
                rows[e.id]=e
        return sorted(rows.values(),key=lambda e:e.id)

    def deletion_preview(self,company,plan,workbook_id,entry_ids):
        with self.db.Session() as s:
            return {e.id:e.revision for e in self._deletion_targets(s,company,plan,workbook_id,entry_ids)}

    def delete_entries(self,company,plan,workbook_id,entry_ids,expected_revisions):
        if not entry_ids:return 0
        self.db.backup('antes_excluir_lancamentos')
        with self.db.Session.begin() as s:
            rows=self._deletion_targets(s,company,plan,workbook_id,entry_ids)
            if {e.id:e.revision for e in rows}!=expected_revisions:raise ValueError('A seleção foi alterada. Atualize a tabela e confirme novamente.')
            for e in rows:
                self._audit(s,e,'__deleted__',False,True,'Excluir lançamento selecionado e seu desdobramento, quando houver')
                e.deleted=True;e.revision+=1
            return len(rows)

    def entry(self,company,entry_id):
        with self.db.Session() as s:return self._scope(s,Entry,company,entry_id)

    def _audit(self,s,e,field,before,after,reason,rule=None,learned=False):
        encode=lambda v:json.dumps(v.isoformat() if isinstance(v,(date,datetime)) else v,ensure_ascii=False)
        s.add(Decision(company_id=e.company_id,entry_id=e.id,field=field,before=encode(before),after=encode(after),user=self.user,reason=reason,rule_id=rule,learned=learned))

    def _prepare_history(self,e,values,formulas,new=False):
        automatic=values.pop('history_auto',None)
        if automatic is None:
            automatic=('history' not in values) if new else bool(formulas.get('history_auto')) and 'history' not in values
        if automatic:
            values['history']=compose_history(*(values.get(k,getattr(e,k)) for k in ('supplier_name','document','description')))
            formulas['history_auto']=True;formulas.pop('history',None)
        else:formulas.pop('history_auto',None)

    def save_entry(self,company,plan,data,entry_id=None,reason='Edição manual',expected_revision=None,_session=None):
        values=dict(data)
        workbook_id=values.pop('workbook_id',None)
        if 'amount' in values:values['amount_cents']=money(values.pop('amount'))
        if 'payment_date' in values:values['payment_date']=parse_date(values['payment_date'])
        if 'period' in values:validate_period(values['period'])
        with (nullcontext(_session) if _session is not None else self.db.Session.begin()) as s:
            self._plan(s,company,plan)
            e=self._scope(s,Entry,company,entry_id) if entry_id else Entry(company_id=company,plan_id=plan,user=self.user,period=validate_period(values.get('period')))
            if entry_id and _session is None and json.loads(e.formulas_json or '{}').get('split_role'):
                raise ValueError('Este lançamento faz parte de um desdobramento. Abra o formulário para editar o conjunto completo.')
            if e.plan_id!=plan:raise ValueError('Este lançamento pertence a outro plano. Selecione o plano correto.')
            workbook=self._entry_workbook(s,company,plan,values.get('period',e.period),e.workbook_id if entry_id and e.workbook_id else workbook_id)
            e.workbook_id=workbook.id
            if expected_revision is not None and entry_id and e.revision!=expected_revision:raise ValueError('Lançamento alterado em outra janela. Reabra antes de salvar.')
            if 'document' in values and 'installment_id' not in values and e.installment_id:
                part=self._scope(s,Installment,company,e.installment_id)
                if not document_matches(values['document'],part.document):values['installment_id']=None
            if 'installment_id' in values:
                identifier=values['installment_id']
                if identifier:
                    part=self._scope(s,Installment,company,int(identifier))
                    if part.plan_id!=plan or not document_matches(values.get('document',e.document),part.document):raise ValueError('A parcela não pertence a este documento/plano.')
                    for linked in s.scalars(select(Entry).where(Entry.company_id==company,Entry.installment_id==part.id,Entry.deleted==False)):
                        if linked.id==e.id or e.group_id and linked.group_id==e.group_id:continue
                        if _session is not None and values.get('group_id') and linked.group_id==values['group_id']:continue
                        raise ValueError('Esta parcela já está vinculada a outro lançamento. Confira antes de duplicar.')
                    values['installment_id']=part.id
                else:values['installment_id']=None
            if not entry_id:s.add(e);s.flush();self._audit(s,e,'__created__',None,e.id,reason)
            formulas=json.loads(e.formulas_json or '{}')
            self._prepare_history(e,values,formulas,new=not entry_id)
            if entry_id and 'reviewed' not in values and any(k in EDITABLE and getattr(e,k)!=v for k,v in values.items()):
                values['reviewed']=False
            for key,value in values.items():
                if key not in EDITABLE:continue
                if key not in ('payment_date','amount_cents','reviewed','installment_id'):value=text(value)
                old=getattr(e,key)
                if old!=value:
                    self._audit(s,e,key,old,value,reason);setattr(e,key,value)
                    formulas.pop('amount' if key=='amount_cents' else key,None)
            supplier=self._supplier(s,company,e.supplier_name)
            e.supplier_id=supplier.id if supplier else None
            if 'description' in values and 'operation' not in values:e.operation=operation_type(e.description)
            e.formulas_json=json.dumps(formulas,ensure_ascii=False);e.updated_at=datetime.now();e.revision=(e.revision or 0)+1
            for code in (e.debit,e.credit):
                account=s.scalar(select(Account).where(Account.company_id==company,Account.plan_id==plan,Account.code==code))
                if account:account.last_used=datetime.now()
            return e.id

    def save_entry_comment(self,company,plan,entry_id,comment,expected_revision=None):
        if not isinstance(comment,str) or len(comment)>10000:raise ValueError('O comentário deve ser um texto de até 10.000 caracteres.')
        comment=comment.strip()
        with self.db.Session.begin() as session:
            self._plan(session,company,plan);entry=self._scope(session,Entry,company,entry_id)
            if entry.plan_id!=plan or entry.deleted:raise ValueError('Lançamento indisponível neste plano.')
            if expected_revision is not None and entry.revision!=expected_revision:raise ValueError('O lançamento mudou em outra janela. Reabra o comentário antes de salvar.')
            previous=entry.internal_comment or ''
            if previous!=comment:
                self._audit(session,entry,'internal_comment',previous,comment,'Comentário interno do Aden; não exportado para Excel')
                entry.internal_comment=comment;entry.updated_at=datetime.now();entry.revision=(entry.revision or 0)+1
        return entry_id

    def split_entry(self,company,entry_id):
        with self.db.Session() as s:
            e=self._scope(s,Entry,company,entry_id)
            if not json.loads(e.formulas_json or '{}').get('split_role'):return None
            rows=list(s.scalars(select(Entry).where(Entry.company_id==company,Entry.group_id==e.group_id,Entry.deleted==False).order_by(Entry.id)))
            roles={json.loads(x.formulas_json or '{}').get('split_role'):x for x in rows if json.loads(x.formulas_json or '{}').get('split_role')!='charge'}
            if 'total' not in roles or 'principal' not in roles:raise ValueError('O desdobramento está incompleto. Confira o histórico antes de editar.')
            meta=json.loads(roles['total'].formulas_json or '{}');side=meta.get('split_side','debit')
            charges=[dict(name=json.loads(x.formulas_json or '{}').get('split_name','Juros'),amount_cents=x.amount_cents,code=getattr(x,side),entry=x) for x in rows if json.loads(x.formulas_json or '{}').get('split_role')=='charge']
            return dict(anchor=roles['total'],principal=roles['principal'],charges=charges,side=side,kind=meta.get('split_kind','interest'),amount_mode=meta.get('split_amount_mode','total'),rows=rows,revisions={x.id:x.revision for x in rows})

    def save_multiple_entry(self,company,plan,data,notes,side='debit',entry_id=None,expected_revisions=None,expected_revision=None):
        """Um total e N notas, gravados juntos e balanceados em centavos."""
        if side not in ('debit','credit'):raise ValueError('Selecione pagamento ou recebimento.')
        values=dict(data);total=money(values.get('amount'));other='credit' if side=='debit' else 'debit'
        if total is None or total<=0:raise ValueError('Informe o valor total do boleto.')
        if len(notes)<2:raise ValueError('Adicione pelo menos duas notas nos lançamentos múltiplos.')
        prepared=[]
        for note in notes:
            amount=money(note.get('amount'));document=text(note.get('document'))
            if not document or amount is None or amount<=0:raise ValueError('Cada nota precisa de número e valor positivo.')
            prepared.append(dict(document=document,cents=amount,supplier_name=text(note.get('supplier_name')) or text(values.get('supplier_name')),description=text(note.get('description')),code=text(note.get('code')),entry_id=note.get('entry_id'),has_identity='entry_id' in note))
        if sum(n['cents'] for n in prepared)!=total:raise ValueError('A soma das notas deve ser exatamente igual ao valor total do boleto.')
        old=self.split_entry(company,entry_id) if entry_id else None
        if old and old['kind']!='multiple':raise ValueError('Este lançamento já pertence a um conjunto de juros. Edite-o na aba de juros.')
        self.db.backup('antes_lancamentos_multiplos')
        with self.db.Session.begin() as session:
            self._plan(session,company,plan)
            if entry_id:
                current=self._scope(session,Entry,company,entry_id)
                if current.deleted or current.plan_id!=plan:raise ValueError('Lançamento indisponível neste plano.')
                if current.group_id and not old:raise ValueError('Este lançamento pertence a um grupo manual. Não é possível dividir apenas uma linha.')
                checks=expected_revisions or ({current.id:expected_revision} if expected_revision is not None else {})
                if old:
                    live=list(session.scalars(select(Entry).where(Entry.company_id==company,Entry.group_id==old['anchor'].group_id,Entry.deleted==False)))
                    if {r.id:r.revision for r in live}!=checks:raise ValueError('O conjunto mudou em outra janela. Reabra antes de salvar.')
                for identifier,revision in checks.items():
                    row=self._scope(session,Entry,company,identifier)
                    if row.deleted or row.plan_id!=plan or row.revision!=revision:raise ValueError('O lançamento mudou em outra janela. Reabra antes de salvar.')
            for code in {text(values.get(other))}|{n['code'] for n in prepared}:
                if not code:continue
                account=session.scalar(select(Account).where(Account.company_id==company,Account.plan_id==plan,Account.code==code))
                if not account or not account.active or not account.verified:raise ValueError(f'A conta {code} não está ativa e confirmada neste plano.')
            group=old['anchor'].group_id if old else uuid.uuid4().hex[:12];used=[]
            previous=[old['principal']]+[n['entry'] for n in old['charges']] if old else []
            valid_ids={r.id for r in previous};selected_ids=set()
            for index,note in enumerate(prepared):
                identifier=note['entry_id'] if note['has_identity'] else previous[index].id if index<len(previous) else None
                if identifier is not None and (identifier not in valid_ids or identifier in selected_ids):raise ValueError('A nota não pertence a este conjunto ou foi repetida. Reabra o lançamento.')
                if identifier is not None:selected_ids.add(identifier)
                note['entry_id']=identifier
            def write(record,identifier,role):
                identifier=self.save_entry(company,plan,record,identifier,reason='Lançamentos múltiplos por nota',_session=session)
                row=self._scope(session,Entry,company,identifier);meta=json.loads(row.formulas_json or '{}')
                for key in tuple(meta):
                    if key.startswith('split_'):meta.pop(key)
                meta.update(split_role=role,split_kind='multiple',split_side=side,split_amount_mode='total',split_name='Nota fiscal' if role!='total' else 'Total do boleto')
                row.formulas_json=json.dumps(meta,ensure_ascii=False);used.append(identifier);return identifier
            result=write(dict(values,group_id=group,installment_id=None,**{side:'',other:text(values.get(other))}),old['anchor'].id if old else entry_id,'total')
            for index,note in enumerate(prepared):
                record=dict(values,group_id=group,installment_id=None,document=note['document'],supplier_name=note['supplier_name'],description=note['description'],amount=br_money(note['cents']),history_auto=True,**{side:note['code'],other:''})
                write(record,note['entry_id'],'principal' if index==0 else 'charge')
            if old:
                for row in old['rows']:
                    if row.id not in used:
                        actual=self._scope(session,Entry,company,row.id);self._audit(session,actual,'__deleted__',False,True,'Remover nota do lançamento múltiplo');actual.deleted=True;actual.revision+=1
            return result

    def save_split_entry(self,company,plan,data,charges,amount_mode='total',side='debit',entry_id=None,expected_revisions=None,expected_revision=None):
        if side not in ('debit','credit') or amount_mode not in ('total','principal'):raise ValueError('Tipo de desdobramento inválido.')
        other='credit' if side=='debit' else 'debit';values=dict(data);old=self.split_entry(company,entry_id) if entry_id else None
        if old and old['kind']=='multiple':raise ValueError('Edite este conjunto pela aba Lançamentos múltiplos.')
        prepared=[]
        for item in charges:
            name=text(item.get('name'));code=text(item.get('code'));amount=money(item.get('amount'))
            if not name or amount is None or amount<=0:raise ValueError('Cada juro/acréscimo precisa de nome e valor positivo. A conta pode ser preenchida depois.')
            prepared.append(dict(name=name,code=code,cents=amount))
        amount=money(values.get('amount'))
        if amount is None or amount<=0:raise ValueError('Informe um valor positivo para o lançamento.')
        extras=sum(x['cents'] for x in prepared);principal=amount-extras if amount_mode=='total' else amount;total=amount if amount_mode=='total' else amount+extras
        if prepared and principal<=0:raise ValueError('Os juros/acréscimos devem ser menores que o total pago. Confira os valores.')
        self.db.backup('antes_lancamento_com_juros')
        with self.db.Session.begin() as s:
            self._plan(s,company,plan)
            if entry_id:
                current=self._scope(s,Entry,company,entry_id)
                if current.plan_id!=plan:raise ValueError('Lançamento de outro plano.')
                if current.group_id and not old:raise ValueError('Este lançamento já está em um grupo manual. Não é possível desdobrar apenas uma linha desse grupo.')
                check=expected_revisions or ({current.id:expected_revision} if expected_revision is not None else {})
                for identifier,revision in check.items():
                    checked=self._scope(s,Entry,company,identifier)
                    if checked.deleted or checked.revision!=revision:raise ValueError('O conjunto foi alterado em outra janela. Reabra antes de salvar.')
            required_codes={text(values.get(side)),text(values.get(other))}|{x['code'] for x in prepared}
            if prepared:
                for code in required_codes:
                    if not code:continue
                    a=s.scalar(select(Account).where(Account.company_id==company,Account.plan_id==plan,Account.code==code))
                    if not a or not a.active or not a.verified:raise ValueError(f'A conta {code} não está ativa e confirmada neste plano.')
            group=old['anchor'].group_id if old else uuid.uuid4().hex[:12]
            anchor=old['anchor'].id if old else entry_id
            used=[]
            def write(record,identifier,role,name=''):
                identifier=self.save_entry(company,plan,record,identifier,reason='Lançamento com juros/acréscimos',_session=s);e=self._scope(s,Entry,company,identifier);meta=json.loads(e.formulas_json or '{}')
                for key in tuple(meta):
                    if key.startswith('split_'):meta.pop(key)
                if role:meta.update(split_role=role,split_name=name,split_side=side,split_amount_mode=amount_mode)
                e.formulas_json=json.dumps(meta,ensure_ascii=False);used.append(identifier);return identifier
            if not prepared:
                result=write(dict(values,group_id=''),anchor,None)
            else:
                result=write(dict(values,amount=br_money(total),group_id=group,**{side:'',other:text(values.get(other))}),anchor,'total')
                write(dict(values,amount=br_money(principal),group_id=group,**{side:text(values.get(side)),other:''}),old['principal'].id if old else None,'principal')
                previous=old['charges'] if old else []
                for i,item in enumerate(prepared):
                    description=' - '.join(x for x in (text(values.get('description')),item['name']) if x)
                    record=dict(values,amount=br_money(item['cents']),description=description,operation=operation_type(item['name']),group_id=group,**{side:item['code'],other:''})
                    if not values.get('history_auto'):record['history']=' - '.join(x for x in (text(values.get('history')),item['name']) if x)
                    write(record,previous[i]['entry'].id if i<len(previous) else None,'charge',item['name'])
            if old:
                for e in old['rows']:
                    if e.id not in used:
                        actual=self._scope(s,Entry,company,e.id);self._audit(s,actual,'__deleted__',False,True,'Remover linha do desdobramento');actual.deleted=True;actual.revision+=1
            return result

    def import_ledger(self,company,plan,path,mode='historico',period=None):
        loaded=read_ledger(path,period);self.db.backup('antes_importacao')
        snapshot=self.db.sources/f"{loaded['hash']}{Path(path).suffix.lower()}"
        if not snapshot.exists():shutil.copy2(path,snapshot)
        with self.db.Session.begin() as s:
            self._plan(s,company,plan)
            previous=s.scalar(select(ImportBatch).where(ImportBatch.company_id==company,ImportBatch.file_hash==loaded['hash']))
            if previous:return {'imported':0,'already_imported':True,'issues':loaded['issues']}
            batch=ImportBatch(company_id=company,file_hash=loaded['hash'],file_name=Path(path).name,source_path=str(Path(path).resolve()),snapshot_path=str(snapshot),mode=mode);s.add(batch);s.flush()
            books={}
            for item in loaded['rows']:
                if item['period'] not in books:
                    w=Workbook(company_id=company,plan_id=plan,period=item['period'],name=Path(path).stem,mode=mode);s.add(w);s.flush();books[item['period']]=w.id
                supplier=self._supplier(s,company,item['supplier_name'])
                bank=item['bank_name']
                if bank and not s.scalar(select(Bank.id).where(Bank.company_id==company,Bank.plan_id==plan,Bank.name==bank)):
                    s.add(Bank(company_id=company,plan_id=plan,name=bank))  # Sem inferir o código de crédito.
                for code in (item['debit'],item['credit']):
                    if code and not s.scalar(select(Account.id).where(Account.company_id==company,Account.plan_id==plan,Account.code==code)):
                        s.add(Account(company_id=company,plan_id=plan,code=code,origin='historico',verified=False,description=''))
                e=Entry(**item,company_id=company,plan_id=plan,workbook_id=books[item['period']],supplier_id=supplier.id if supplier else None,import_id=batch.id,operation=operation_type(item['description']),origin=mode,user=self.user)
                s.add(e)
            return {'imported':len(loaded['rows']),'already_imported':False,'issues':loaded['issues']}

    def bank_rules(self,company,plan):
        with self.db.Session() as s:
            return list(s.scalars(select(BankRule).where(BankRule.company_id==company,BankRule.plan_id==plan).order_by(BankRule.id)))

    def save_bank_rule(self,company,plan,data,rule_id=None):
        term=text(data.get('contains'));debit=text(data.get('debit'));credit=text(data.get('credit'));supplier_id=data.get('supplier_id') or None
        if not normalize(term) and not supplier_id:raise ValueError('Informe uma Conta, um fornecedor ou os dois como condição.')
        if not debit and not credit:raise ValueError('Informe pelo menos uma conta de débito ou crédito para preencher.')
        with self.db.Session.begin() as s:
            self._plan(s,company,plan)
            if supplier_id:self._scope(s,Supplier,company,supplier_id)
            r=self._scope(s,BankRule,company,rule_id) if rule_id else BankRule(company_id=company,plan_id=plan)
            if r.plan_id!=plan:raise ValueError('Regra de outro plano.')
            for other in s.scalars(select(BankRule).where(BankRule.company_id==company,BankRule.plan_id==plan)):
                if other.id!=rule_id and other.supplier_id==supplier_id and normalize(other.contains)==normalize(term):
                    raise ValueError('Já existe uma regra com essa Conta e fornecedor. Edite a regra existente para definir débito e crédito.')
            r.contains=term;r.supplier_id=supplier_id;r.debit=debit;r.credit=credit;r.active=data.get('active',True);s.add(r);s.flush();return r.id

    def rule_accounts(self,company,plan,bank_name='',supplier_name=''):
        name=' '+normalize(bank_name)+' '
        with self.db.Session() as s:
            self._plan(s,company,plan)
            supplier=self._supplier(s,company,supplier_name,False)
        applicable=[r for r in self.bank_rules(company,plan) if r.active and (not r.supplier_id or supplier and r.supplier_id==supplier.id) and (not r.contains or (' '+normalize(r.contains)+' ') in name)]
        values={};conflicts=[]
        for field in ('debit','credit'):
            candidates=[r for r in applicable if getattr(r,field)]
            if not candidates:continue
            rank=max(bool(r.supplier_id)+bool(r.contains) for r in candidates)
            codes={getattr(r,field) for r in candidates if bool(r.supplier_id)+bool(r.contains)==rank}
            if len(codes)==1:values[field]=codes.pop()
            else:conflicts.append(field)
        return {'values':values,'conflicts':conflicts}

    def bank_debit(self,company,plan,name):
        return self.rule_accounts(company,plan,name)['values'].get('debit','')

    def rules(self,company,plan):
        with self.db.Session() as s:return list(s.scalars(select(Rule).where(Rule.company_id==company,Rule.plan_id==plan).order_by(Rule.priority.desc(),Rule.id)))

    def save_rule(self,company,plan,data,rule_id=None):
        with self.db.Session.begin() as s:
            self._plan(s,company,plan);self._scope(s,Supplier,company,data['supplier_id'])
            if not text(data.get('operation')):raise ValueError('Informe o tipo de operação. Uma regra universal por fornecedor não é permitida.')
            if rule_id:
                r=self._scope(s,Rule,company,rule_id)
                if r.plan_id!=plan:raise ValueError('Regra de outro plano.')
            else:r=Rule(company_id=company,plan_id=plan);s.add(r)
            for field in ('supplier_id','operation','bank_name','contains','debit','credit','description','history_pattern','priority','approved','active'):
                if field in data:setattr(r,field,data[field])
            s.flush();return r.id

    def suggest(self,company,plan,data):
        with self.db.Session() as s:
            supplier=self._supplier(s,company,data.get('supplier_name'),False)
            if not supplier:return {'level':'Sem sugestão','reason':'Fornecedor sem histórico identificado. Variações semelhantes precisam de confirmação.','values':{}}
            operation=data.get('operation') or operation_type(data.get('description'))
            rules=list(s.scalars(select(Rule).where(Rule.company_id==company,Rule.plan_id==plan,Rule.supplier_id==supplier.id,Rule.approved==True,Rule.active==True,Rule.operation==operation)))
            applicable=[r for r in rules if (not r.bank_name or r.bank_name==data.get('bank_name')) and (not r.contains or normalize(r.contains) in normalize(data.get('description')))]
            if applicable:
                rank=lambda r:(r.priority,bool(r.bank_name)+bool(r.contains))
                best_rank=max(map(rank,applicable));best=[r for r in applicable if rank(r)==best_rank]
                variants={(r.debit,r.credit,r.description,r.history_pattern) for r in best}
                if len(variants)!=1:return {'level':'Revisão necessária','reason':'Há regras aprovadas conflitantes com a mesma prioridade.','values':{}}
                r=best[0];values={k:getattr(r,k) for k in ('debit','credit','description') if getattr(r,k)}
                if r.history_pattern:
                    try:values['history']=r.history_pattern.format(fornecedor=data.get('supplier_name',''),documento=data.get('document',''),descricao=data.get('description',''))
                    except (KeyError,ValueError):return {'level':'Revisão necessária','reason':'O padrão de histórico contém campos inválidos.','values':{}}
                return {'level':'Confirmado','reason':f'Regra aprovada #{r.id}, operação {operation}; banco: {r.bank_name or "qualquer"}.','values':values,'rule_id':r.id}
            historical=list(s.scalars(select(Entry).where(Entry.company_id==company,Entry.plan_id==plan,Entry.supplier_id==supplier.id,Entry.deleted==False,Entry.operation==operation)))
            historical=[e for e in historical if (not data.get('bank_name') or e.bank_name==data['bank_name']) and (e.debit or e.credit)]
            patterns=Counter((e.debit,e.credit) for e in historical)
            if not patterns:return {'level':'Sem sugestão','reason':'Não há histórico equivalente para esta operação e banco.','values':{}}
            if len(patterns)>1:return {'level':'Revisão necessária','reason':f'{len(patterns)} classificações diferentes em {len(historical)} lançamentos equivalentes.','values':{},'patterns':dict((str(k),v) for k,v in patterns.items())}
            pair,n=patterns.most_common(1)[0]
            if n<3:return {'level':'Sem sugestão','reason':f'Apenas {n} ocorrência(s); evidência insuficiente para criar um padrão.','values':{}}
            return {'level':'Provável','reason':f'Débito {pair[0] or "vazio"} / crédito {pair[1] or "vazio"} em {n} lançamentos da mesma empresa, plano, operação e banco. Não é uma regra aprovada.','values':{k:v for k,v in zip(('debit','credit'),pair) if v}}

    def apply_suggestion(self,company,entry_id,rule=False):
        e=self.entry(company,entry_id)
        values={k:getattr(e,k) for k in ('supplier_name','description','operation','bank_name','document')}
        suggestion=self.suggest(company,e.plan_id,values)
        changes={k:v for k,v in suggestion['values'].items() if not getattr(e,k)}
        if changes:self.save_entry(company,e.plan_id,changes,e.id,reason=f"Sugestão aceita: {suggestion['reason']}",expected_revision=e.revision)
        return suggestion

    def batch_update(self,company,plan,entry_ids,changes,reason='Edição em lote'):
        if not entry_ids:return
        if 'installment_id' in changes:raise ValueError('Vincule a parcela pelo formulário do lançamento.')
        values=dict(changes)
        if 'amount' in values:values['amount_cents']=money(values.pop('amount'))
        if 'payment_date' in values:values['payment_date']=parse_date(values['payment_date'])
        if set(values)-EDITABLE:raise ValueError('Campo não permitido na edição em lote.')
        if 'period' in values:validate_period(values['period'])
        self.db.backup('antes_edicao_lote')
        with self.db.Session.begin() as s:
            self._plan(s,company,plan)
            for identifier in entry_ids:
                e=self._scope(s,Entry,company,identifier)
                if e.plan_id!=plan:raise ValueError('A seleção inclui outro plano de contas.')
                if json.loads(e.formulas_json or '{}').get('split_role') and set(values)-{'reviewed'}:raise ValueError('Edite o desdobramento pelo formulário, para manter os valores balanceados.')
                formulas=json.loads(e.formulas_json or '{}')
                row_values=dict(values);self._prepare_history(e,row_values,formulas)
                if 'document' in row_values and e.installment_id and not document_matches(row_values['document'],self._scope(s,Installment,company,e.installment_id).document):row_values['installment_id']=None
                for field,value in row_values.items():
                    if field not in ('payment_date','amount_cents','reviewed','installment_id'):value=text(value)
                    if getattr(e,field)!=value:
                        self._audit(s,e,field,getattr(e,field),value,reason);setattr(e,field,value)
                        formulas.pop('amount' if field=='amount_cents' else field,None)
                supplier=self._supplier(s,company,e.supplier_name);e.supplier_id=supplier.id if supplier else None
                if 'description' in values and 'operation' not in values:e.operation=operation_type(e.description)
                if 'reviewed' not in values:e.reviewed=False
                e.formulas_json=json.dumps(formulas,ensure_ascii=False);e.revision+=1;e.updated_at=datetime.now()

    def duplicates(self,company):
        rows=self.entries(company);groups={}
        for e in rows:
            key=(e.plan_id,e.workbook_id,e.payment_date,normalize(e.supplier_name),e.document,e.amount_cents,e.debit,e.credit,e.bank_name)
            if e.amount_cents is not None and e.supplier_name:groups.setdefault(key,[]).append(e.id)
        return {identifier:ids for ids in groups.values() if len(ids)>1 for identifier in ids}

    def paste_entries(self,company,plan,changes):
        """Uma colagem inteira é uma transação: nunca deixa apenas metade aplicada."""
        parsed=[]
        for identifier,data in changes:
            data=dict(data)
            if 'installment_id' in data:raise ValueError('Vincule a parcela pelo formulário do lançamento.')
            if 'amount' in data:data['amount_cents']=money(data.pop('amount'))
            if 'payment_date' in data:data['payment_date']=parse_date(data['payment_date'])
            if set(data)-EDITABLE:raise ValueError('Campo não permitido.')
            parsed.append((identifier,data))
        self.db.backup('antes_colagem')
        with self.db.Session.begin() as s:
            self._plan(s,company,plan)
            for identifier,data in parsed:
                e=self._scope(s,Entry,company,identifier)
                if e.plan_id!=plan:raise ValueError('Lançamento de outro plano.')
                if json.loads(e.formulas_json or '{}').get('split_role'):raise ValueError('Edite o desdobramento pelo formulário, para manter os valores balanceados.')
                formulas=json.loads(e.formulas_json or '{}')
                self._prepare_history(e,data,formulas)
                if 'document' in data and e.installment_id and not document_matches(data['document'],self._scope(s,Installment,company,e.installment_id).document):data['installment_id']=None
                for key,value in data.items():
                    if key not in ('payment_date','amount_cents','reviewed','installment_id'):value=text(value)
                    if getattr(e,key)!=value:self._audit(s,e,key,getattr(e,key),value,'Colagem na tabela');setattr(e,key,value);formulas.pop('amount' if key=='amount_cents' else key,None)
                supplier=self._supplier(s,company,e.supplier_name);e.supplier_id=supplier.id if supplier else None
                if 'description' in data:e.operation=operation_type(e.description)
                e.formulas_json=json.dumps(formulas,ensure_ascii=False);e.reviewed=False;e.revision+=1;e.updated_at=datetime.now()

    def validate(self,company,entries):
        duplicates=self.duplicates(company);issues={}
        with self.db.Session() as s:
            accounts={(a.plan_id,a.code):a for a in s.scalars(select(Account).where(Account.company_id==company))}
            groups={}
            for e in self.entries(company):
                if e.group_id:groups.setdefault(e.group_id,[]).append(e)
            for e in entries:
                problems=[]
                for field,label in [('payment_date','Data Pgto'),('supplier_name','Fornecedor'),('bank_name','Conta')]:
                    if not getattr(e,field):problems.append(f'{label} não informado')
                if e.amount_cents is None:problems.append('Valor Principal não informado')
                if e.amount_cents is not None and e.amount_cents<=0:problems.append('Valor deve ser positivo; revise estorno ou sinal')
                if not e.debit or not e.credit:
                    if not e.group_id:problems.append('Débito/crédito incompleto; informe as contas ou vincule o desdobramento')
                for code in (e.debit,e.credit):
                    if not code:continue
                    a=accounts.get((e.plan_id,code))
                    if not a:problems.append(f'Conta {code} inexistente neste plano')
                    elif not a.active:problems.append(f'Conta {code} inativa')
                    elif not a.verified:problems.append(f'Conta {code} sem descrição/cadastro confirmado')
                if e.group_id:
                    group=groups[e.group_id]
                    meta=json.loads(e.formulas_json or '{}')
                    if meta.get('split_role'):
                        required_side=meta.get('split_side','debit')
                        if meta['split_role']=='total':required_side='credit' if required_side=='debit' else 'debit'
                        if not getattr(e,required_side):problems.append(('Conta Debito' if required_side=='debit' else 'Conta Credito')+' não informada nesta linha')
                    debit=sum(x.amount_cents or 0 for x in group if x.debit)
                    credit=sum(x.amount_cents or 0 for x in group if x.credit)
                    if debit!=credit:problems.append(f'Grupo desequilibrado: diferença de R$ {abs(debit-credit)/100:.2f}')
                    if len({x.period for x in group})>1:problems.append('Grupo contém competências diferentes')
                    if len(group)<2 or debit<=0 or credit<=0 or any(not x.debit and not x.credit for x in group):problems.append('Desdobramento incompleto: confira as linhas e os dois lados da operação')
                    if len({x.plan_id for x in group})>1:problems.append('Grupo contém planos diferentes')
                    if len({x.workbook_id for x in group})>1:problems.append('Grupo contém planilhas diferentes')
                if e.id in duplicates:problems.append('Possível duplicidade: conferir linhas '+', '.join(map(str,duplicates[e.id])))
                if not e.reviewed:problems.append('Conferência não aprovada')
                if problems:issues[e.id]=problems
        return issues

    def decisions(self,company):
        with self.db.Session() as s:return list(s.scalars(select(Decision).where(Decision.company_id==company).order_by(Decision.id.desc()).limit(2000)))

    def undo(self,company,decision_id):
        self.db.backup('antes_desfazer')
        with self.db.Session.begin() as s:
            d=self._scope(s,Decision,company,decision_id)
            if d.undone:raise ValueError('Esta alteração já foi desfeita.')
            e=self._scope(s,Entry,company,d.entry_id)
            if d.field=='internal_comment':
                if e.deleted:raise ValueError('Restaure o lançamento antes de alterar seu comentário.')
                if json.dumps(e.internal_comment or '',ensure_ascii=False)!=d.after:raise ValueError('O comentário mudou novamente. Desfaça a alteração mais recente primeiro.')
                before=json.loads(d.before);self._audit(s,e,'internal_comment',e.internal_comment,before,'Desfazer comentário #'+str(d.id));e.internal_comment=before;e.updated_at=datetime.now();e.revision+=1;d.undone=True;return
            if json.loads(e.formulas_json or '{}').get('split_role') and d.field!='reviewed':raise ValueError('Este registro faz parte de um desdobramento. Edite o conjunto pelo formulário ou restaure o backup anterior.')
            if d.field=='__created__':
                later=s.scalar(select(Decision.id).where(Decision.entry_id==e.id,Decision.id>d.id,Decision.field!='__created__',Decision.undone==False))
                if later:raise ValueError('Desfaça primeiro as alterações deste lançamento.')
                e.deleted=True
            else:
                if d.field not in EDITABLE:raise ValueError('Alteração não reversível por este comando.')
                encode=lambda v:json.dumps(v.isoformat() if isinstance(v,(date,datetime)) else v,ensure_ascii=False)
                if encode(getattr(e,d.field))!=d.after:raise ValueError('O campo mudou novamente. Desfaça a alteração mais recente primeiro.')
                before=json.loads(d.before)
                if d.field=='installment_id' and before:
                    part=self._scope(s,Installment,company,before)
                    if part.plan_id!=e.plan_id or not document_matches(e.document,part.document):raise ValueError('A parcela anterior não corresponde mais ao documento deste lançamento.')
                    for linked in s.scalars(select(Entry).where(Entry.company_id==company,Entry.installment_id==before,Entry.deleted==False)):
                        if linked.id!=e.id and not (e.group_id and e.group_id==linked.group_id):raise ValueError('A parcela anterior já está vinculada a outro lançamento.')
                if d.field=='payment_date':before=parse_date(before)
                self._audit(s,e,d.field,getattr(e,d.field),before,'Desfazer alteração #'+str(d.id))
                setattr(e,d.field,before)
                if d.field=='supplier_name':
                    supplier=self._supplier(s,company,before);e.supplier_id=supplier.id if supplier else None
                formulas=json.loads(e.formulas_json or '{}')
                if d.field=='history':
                    formulas.pop('history_auto',None);formulas.pop('history',None)
                elif d.field in ('supplier_name','document','description') and formulas.get('history_auto'):
                    history=compose_history(e.supplier_name,e.document,e.description)
                    if history!=e.history:self._audit(s,e,'history',e.history,history,'Atualizar complemento ao desfazer');e.history=history
                    formulas.pop('history',None)
                e.formulas_json=json.dumps(formulas,ensure_ascii=False)
                e.revision+=1;e.reviewed=False
            d.undone=True

    def template(self,company,period=None):
        with self.db.Session() as s:
            q=select(ImportBatch).where(ImportBatch.company_id==company).order_by(ImportBatch.id.desc())
            if period:
                found=s.scalar(select(ImportBatch).join(Entry,Entry.import_id==ImportBatch.id).where(ImportBatch.company_id==company,Entry.period==period).order_by(ImportBatch.id.desc()))
                if found:return found.snapshot_path
            batch=s.scalar(q);return batch.snapshot_path if batch else None

    def export(self,company,period,path,allow_pending=False,template=None,entry_ids=None):
        validate_period(period);rows=self.entries(company,period)
        if entry_ids is not None:rows=[e for e in rows if e.id in entry_ids]
        if not rows:raise ValueError('Não há lançamentos selecionados nesta competência.')
        if Path(path).resolve().parent==self.db.sources.resolve():raise ValueError('A pasta de originais é protegida. Escolha outro destino.')
        with self.db.Session() as s:
            originals={Path(b.source_path).resolve() for b in s.scalars(select(ImportBatch))}
        if Path(path).resolve() in originals:raise ValueError('O arquivo é uma planilha original importada. Escolha outro nome.')
        issues=self.validate(company,rows)
        if issues and not allow_pending:raise ValueError(f'{len(issues)} lançamento(s) com pendências. Confira a validação ou autorize uma exportação de pendências.')
        result=write_ledger(path,rows,template or self.template(company,period))
        report=Path(path).with_suffix('.conferencia.json')
        report.write_text(json.dumps({'company_id':company,'period':period,'rows':len(compact_ledger_rows(rows)),'source_parts':len(rows),'pending':issues,'authorized_pending':allow_pending},ensure_ascii=False,indent=2),encoding='utf-8')
        return result
