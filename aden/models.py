from datetime import datetime
from sqlalchemy import Column,Integer,String,Text,Boolean,Date,DateTime,ForeignKey,UniqueConstraint
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase): pass

class Company(Base):
    __tablename__='companies'
    id=Column(Integer,primary_key=True)
    name=Column(String,nullable=False)
    trade_name=Column(String,default='')
    tax_id=Column(String,default='')
    external_code=Column(String,default='')
    active=Column(Boolean,default=True)
    created_at=Column(DateTime,default=datetime.now)

class Plan(Base):
    __tablename__='plans'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    name=Column(String,nullable=False)
    synced_at=Column(DateTime)
    external_id=Column(String,default='')
    __table_args__=(UniqueConstraint('company_id','name'),)

class LumenClient(Base):
    __tablename__='lumen_clients'
    id=Column(Integer,primary_key=True)
    source_key=Column(String,nullable=False,index=True)
    external_id=Column(String,nullable=False)
    legal_name=Column(String,nullable=False)
    trade_name=Column(String,default='')
    display_name=Column(String,default='')
    tax_id=Column(String,default='',index=True)
    registration_type=Column(String,default='')
    email=Column(String,default='')
    phone=Column(String,default='')
    address_json=Column(Text,default='{}')
    source_status=Column(String,default='')
    started_at=Column(String,default='')
    last_seen_at=Column(DateTime,nullable=False)
    missing=Column(Boolean,default=False)
    __table_args__=(UniqueConstraint('source_key','external_id'),)

class LumenCompanyLink(Base):
    __tablename__='lumen_company_links'
    id=Column(Integer,primary_key=True)
    source_key=Column(String,nullable=False,index=True)
    client_id=Column(ForeignKey('lumen_clients.id'),nullable=False)
    company_id=Column(ForeignKey('companies.id'),nullable=False)
    manual=Column(Boolean,default=False)
    ignored=Column(Boolean,default=False)
    __table_args__=(UniqueConstraint('source_key','company_id'),)

class LumenSync(Base):
    __tablename__='lumen_sync_runs'
    id=Column(Integer,primary_key=True)
    source_key=Column(String,nullable=False,index=True)
    status=Column(String,nullable=False)
    started_at=Column(DateTime,nullable=False)
    finished_at=Column(DateTime)
    pages=Column(Integer,default=0)
    records=Column(Integer,default=0)
    error=Column(String,default='')

class Account(Base):
    __tablename__='accounts'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    code=Column(String,nullable=False)
    classification=Column(String,default='')
    description=Column(String,default='')
    search_text=Column(String,default='')
    nature=Column(String,default='')
    kind=Column(String,default='analitica')
    active=Column(Boolean,default=True)
    verified=Column(Boolean,default=False)
    favorite=Column(Boolean,default=False)
    origin=Column(String,default='manual')
    last_used=Column(DateTime)
    external_id=Column(String,default='')
    cost_center=Column(String,default='')
    source_json=Column(Text,default='{}')
    __table_args__=(UniqueConstraint('company_id','plan_id','code'),)

class Supplier(Base):
    __tablename__='suppliers'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    name=Column(String,nullable=False)
    original_name=Column(String,default='')
    tax_id=Column(String,default='')
    active=Column(Boolean,default=True)
    notes=Column(Text,default='')
    created_at=Column(DateTime,default=datetime.now)

class Alias(Base):
    __tablename__='aliases'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False)
    supplier_id=Column(ForeignKey('suppliers.id'),nullable=False)
    name=Column(String,nullable=False)
    normalized=Column(String,nullable=False)
    __table_args__=(UniqueConstraint('company_id','normalized'),)

class Bank(Base):
    __tablename__='banks'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    name=Column(String,nullable=False)
    bank=Column(String,default='')
    agency=Column(String,default='')
    number=Column(String,default='')
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    credit=Column(String,default='')
    active=Column(Boolean,default=True)
    notes=Column(Text,default='')
    __table_args__=(UniqueConstraint('company_id','name','plan_id'),)

class ImportBatch(Base):
    __tablename__='imports'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False)
    file_hash=Column(String,nullable=False)
    file_name=Column(String,nullable=False)
    source_path=Column(Text,nullable=False)
    snapshot_path=Column(Text,nullable=False)
    mode=Column(String,default='historico')
    created_at=Column(DateTime,default=datetime.now)
    __table_args__=(UniqueConstraint('company_id','file_hash'),)

class Workbook(Base):
    __tablename__='workbooks'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    period=Column(String,nullable=False,index=True)
    name=Column(String,nullable=False)
    mode=Column(String,default='manual')
    created_at=Column(DateTime,default=datetime.now)

class Entry(Base):
    __tablename__='entries'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    period=Column(String,nullable=False,index=True)
    workbook_id=Column(ForeignKey('workbooks.id'),index=True)
    payment_date=Column(Date)
    supplier_id=Column(ForeignKey('suppliers.id'))
    supplier_name=Column(String,default='')
    description=Column(Text,default='')
    history=Column(Text,default='')
    document=Column(String,default='')
    amount_cents=Column(Integer)
    bank_name=Column(String,default='')
    debit=Column(String,default='')
    credit=Column(String,default='')
    installment_id=Column(ForeignKey('installments.id'),index=True)
    operation=Column(String,default='principal')
    group_id=Column(String,index=True)
    origin=Column(String,default='manual')
    import_id=Column(ForeignKey('imports.id'))
    source_sheet=Column(String)
    source_row=Column(Integer)
    original_json=Column(Text,default='{}')
    formulas_json=Column(Text,default='{}')
    reviewed=Column(Boolean,default=False)
    internal_comment=Column(Text,nullable=False,default='',server_default='')
    deleted=Column(Boolean,default=False)
    revision=Column(Integer,default=1)
    user=Column(String,default='')
    created_at=Column(DateTime,default=datetime.now)
    updated_at=Column(DateTime,default=datetime.now)
    __table_args__=(UniqueConstraint('import_id','source_sheet','source_row'),)

class Rule(Base):
    __tablename__='rules'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    supplier_id=Column(ForeignKey('suppliers.id'),nullable=False)
    operation=Column(String,nullable=False)
    bank_name=Column(String,default='')
    contains=Column(String,default='')
    debit=Column(String,default='')
    credit=Column(String,default='')
    description=Column(String,default='')
    history_pattern=Column(Text,default='')
    priority=Column(Integer,default=10)
    approved=Column(Boolean,default=False)
    active=Column(Boolean,default=True)
    origin=Column(String,default='manual')
    last_used=Column(DateTime)

class Decision(Base):
    __tablename__='decisions'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    entry_id=Column(ForeignKey('entries.id'))
    field=Column(String,nullable=False)
    before=Column(Text,default='')
    after=Column(Text,default='')
    rule_id=Column(ForeignKey('rules.id'))
    user=Column(String,nullable=False)
    reason=Column(Text,default='')
    learned=Column(Boolean,default=False)
    undone=Column(Boolean,default=False)
    created_at=Column(DateTime,default=datetime.now)


class BankRule(Base):
    __tablename__='bank_rules'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False)
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    contains=Column(String,nullable=False,default='')
    supplier_id=Column(ForeignKey('suppliers.id'))
    debit=Column(String,nullable=False,default='')
    credit=Column(String,nullable=False,default='')
    active=Column(Boolean,default=True)

class GuiaProposal(Base):
    __tablename__='guia_proposals'
    id=Column(String,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    kind=Column(String,nullable=False)
    payload_json=Column(Text,nullable=False)
    status=Column(String,nullable=False,default='pending')
    result_json=Column(Text,default='{}')
    created_at=Column(DateTime,default=datetime.now)
    applied_at=Column(DateTime)
    created_by=Column(String,default='')


class Installment(Base):
    __tablename__='installments'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    record_key=Column(String,nullable=False)
    document=Column(String,nullable=False)
    supplier_name=Column(String,nullable=False)
    issue_date=Column(Date)
    invoice_cents=Column(Integer)
    number=Column(Integer,nullable=False)
    total=Column(Integer,nullable=False)
    amount_cents=Column(Integer,nullable=False)
    paid_date=Column(Date)
    notes=Column(Text,default='')
    source_file=Column(Text,default='')
    source_hash=Column(String,default='')
    source_sheet=Column(String,default='')
    source_row=Column(Integer)
    raw_json=Column(Text,default='{}')
    edited=Column(Boolean,default=False)
    active=Column(Boolean,default=True)
    __table_args__=(UniqueConstraint('company_id','plan_id','record_key'),)


class AlterdataHistory(Base):
    __tablename__='alterdata_history'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False,index=True)
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    movement_id=Column(String,nullable=False)
    posting_key=Column(String,default='')
    payment_date=Column(Date,nullable=False)
    history=Column(Text,default='')
    history_normalized=Column(Text,default='')
    document=Column(String,default='')
    side=Column(String,nullable=False)
    account_code=Column(String,nullable=False)
    account_description=Column(String,default='')
    contra_code=Column(String,default='')
    amount_cents=Column(Integer,nullable=False)
    __table_args__=(UniqueConstraint('company_id','plan_id','movement_id'),)

class AlterdataHistorySync(Base):
    __tablename__='alterdata_history_sync'
    id=Column(Integer,primary_key=True)
    company_id=Column(ForeignKey('companies.id'),nullable=False)
    plan_id=Column(ForeignKey('plans.id'),nullable=False)
    external_company=Column(String,nullable=False)
    external_plan=Column(String,nullable=False)
    start_date=Column(Date,nullable=False)
    end_date=Column(Date,nullable=False)
    count=Column(Integer,nullable=False)
    synced_at=Column(DateTime,default=datetime.now)
    __table_args__=(UniqueConstraint('company_id','plan_id'),)
