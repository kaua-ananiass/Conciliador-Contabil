"""Cadastro de parcelas: datas da fonte representam pagamentos realizados, nunca vencimentos."""
import re,json,hashlib,shutil
from contextlib import nullcontext
from datetime import date,datetime
from pathlib import Path
from sqlalchemy import select
from openpyxl import load_workbook
from .domain import text,normalize,money,parse_date
from .excel_io import identifier,arithmetic
from .models import Installment,Entry,Company,Decision

def suggest_installment_count(invoice_cents,boleto_cents):
    if type(invoice_cents) is not int or type(boleto_cents) is not int or not 0<boleto_cents<invoice_cents:return None
    count=(invoice_cents+boleto_cents//2)//boleto_cents
    return count if 2<=count<=360 and abs(invoice_cents-count*boleto_cents)<=max(5,count) else None

def calculated_installments(invoice_cents,boleto_cents,total,current=1):
    """Preserva o boleto atual; diferença de centavos/saldo fica na última outra parcela."""
    if any(type(v) is not int for v in (invoice_cents,boleto_cents,total,current)) or not 2<=total<=360 or not 1<=current<=total or not 0<boleto_cents<invoice_cents:
        raise ValueError('Informe o total da nota, o boleto menor que a nota, 2 a 360 parcelas e a parcela atual válida.')
    amounts=[boleto_cents]*total;adjusted=total-1 if current<total else total-2
    amounts[adjusted]+=invoice_cents-sum(amounts)
    if any(value<=0 for value in amounts):raise ValueError('Essa quantidade não cabe no total da nota com o valor do boleto informado. Confira a quantidade.')
    return amounts

def document_key(value):
    raw=re.sub(r'[^A-Z0-9]','',normalize(value).upper())
    return raw.lstrip('0') or '0' if raw.isdigit() else raw

def document_installment_hint(value):
    match=re.fullmatch(r'\s*(\d+)\s*-\s*(\d+)\s*/\s*(\d+)\s*',str(value or ''))
    return (match[1],int(match[2]),int(match[3])) if match else None

def document_matches(query,document):
    hint=document_installment_hint(query)
    key=document_key(hint[0] if hint else query)
    if not key:return False
    return key==document_key(document) or any(key==document_key(part) for part in re.split(r'[_+;,]',document) if part.strip())

def record_key(data):
    parts=[document_key(data['document']),normalize(data['supplier_name']),str(data.get('issue_date') or ''),str(data['number'])]
    return hashlib.sha256(json.dumps(parts,ensure_ascii=False).encode()).hexdigest()

INSTALLMENT_HEADERS=['data emissao nf','numero','fornecedor','valor nf','qnt parcela','valor parcela','pagamento boleto','descricao']

def installment_header(sheet):
    for row in sheet.iter_rows(min_row=1,max_row=min(sheet.max_row,15)):
        labels={normalize(c.value):c.column for c in row if c.value is not None}
        if all(key in labels for key in INSTALLMENT_HEADERS):return row[0].row,labels
    return None

def installment_sheets(path):
    book=load_workbook(path,data_only=False,read_only=True)
    try:return [sheet.title for sheet in book if installment_header(sheet)]
    finally:book.close()

def read_installments(path,sheet_name=None):
    path=Path(path);book=load_workbook(path,data_only=False);cached=load_workbook(path,data_only=True);records=[];sheets=[]
    wanted=INSTALLMENT_HEADERS
    try:
        available=[sheet.title for sheet in book if installment_header(sheet)]
        if sheet_name is None:
            if len(available)>1:raise ValueError('Escolha a aba da empresa que deseja importar. O arquivo contém várias abas de parcelamentos.')
            sheet_name=available[0] if available else None
        elif sheet_name not in available:raise ValueError('A aba selecionada não contém os oito cabeçalhos da planilha de parcelamentos.')
        for sheet in book:
            if sheet.title!=sheet_name:continue
            found=installment_header(sheet)
            if not found:continue
            sheets.append(sheet.title);start,labels=found
            for index in range(start+1,sheet.max_row+1):
                cells={key:sheet.cell(index,labels[key]) for key in wanted}
                if not any(cells[k].value is not None for k in wanted):continue
                def value(key):
                    cell=cells[key]
                    if cell.data_type!='f':return cell.value
                    result=cached[sheet.title][cell.coordinate].value
                    return result if result is not None else arithmetic(cell.value,sheet)
                try:
                    fraction=re.fullmatch(r'\s*(\d+)\s*/\s*(\d+)\s*',str(value('qnt parcela') or ''))
                    if not fraction:raise ValueError('Parcela deve estar no formato 1/4.')
                    number,total=map(int,fraction.groups());amount=money(value('valor parcela'))
                    item=dict(document=identifier(cells['numero']),supplier_name=text(value('fornecedor')),issue_date=parse_date(value('data emissao nf')),invoice_cents=money(value('valor nf')),number=number,total=total,amount_cents=amount,paid_date=parse_date(value('pagamento boleto')),notes=text(value('descricao')),source_sheet=sheet.title,source_row=index)
                    if not item['document'] or not item['supplier_name'] or not 1<=number<=total or amount is None or amount<=0:raise ValueError('Documento, fornecedor, parcela ou valor inválido.')
                    item['record_key']=record_key(item)
                    item['raw_json']=json.dumps({c.coordinate:{'value':str(c.value),'format':c.number_format} for c in sheet[index] if c.value is not None},ensure_ascii=False)
                    records.append(item)
                except Exception as error:raise ValueError(f'{sheet.title}, linha {index}: {error}') from error
        if not records:raise ValueError('Não encontrei parcelas com os oito cabeçalhos da planilha de referência.')
        keys=[r['record_key'] for r in records]
        if len(keys)!=len(set(keys)):raise ValueError('Há parcelas duplicadas para o mesmo documento, fornecedor e data de emissão. Revise a fonte.')
        return records
    finally:book.close();cached.close()

class InstallmentsMixin:
    def create_fiscal_installment_contract(self,company,plan,note,total,current,boleto_cents,supplier_name=None,_session=None):
        from .fiscal import invoice_number
        document=text(note.get('number'));invoice=note.get('amount_cents');supplier=text(supplier_name or note.get('supplier'));issued=parse_date(note.get('issue_date'))
        if not invoice_number(document) or not supplier or supplier.startswith('Participante sem cadastro') or note.get('number_range'):raise ValueError('Selecione uma nota individual e informe o fornecedor antes de criar as parcelas.')
        if str(note.get('cancelled','')).upper() in ('S','TRUE','1'):raise ValueError('A nota está marcada como cancelada no fiscal. Confira antes de cadastrar o parcelamento.')
        amounts=calculated_installments(invoice,boleto_cents,total,current)
        source_company=str(note.get('fiscal_company_code','')).lstrip('0')
        record=text(note.get('record_key') or (str(note.get('source_table',''))+':'+str(note.get('id',''))))
        if not note.get('source_table') or not note.get('id') or not source_company:raise ValueError('A nota está sem identificação da origem. Selecione-a novamente no fiscal.')
        def validate(session):
            self._plan(session,company,plan);local=session.get(Company,company)
            if not local or str(local.external_code or '').lstrip('0')!=source_company:raise ValueError('A nota pertence a outra empresa ou o vínculo fiscal mudou.')
            for part in session.scalars(select(Installment).where(Installment.company_id==company,Installment.plan_id==plan)):
                metadata=json.loads(part.raw_json or '{}')
                if metadata.get('fiscal_record_key')==record or (document_matches(document,part.document) and normalize(part.supplier_name)==normalize(supplier) and (not issued or not part.issue_date or issued==part.issue_date)):
                    raise ValueError('Já existe parcelamento desta nota/fornecedor. Use ou confira as parcelas cadastradas; nenhum novo cadastro foi feito.')
        if _session is None:
            with self.db.Session() as session:validate(session)
            self.db.backup('antes_criar_parcelamento_fiscal')
        metadata=dict(fiscal_record_key=record,fiscal_company_code=source_company,source_table=note['source_table'],source=note.get('source',''),series=note.get('series',''),current_number_at_creation=current,calculation='boleto atual preservado; saldo ajustado na última outra parcela',invoice_cents=invoice,boleto_cents=boleto_cents)
        with (nullcontext(_session) if _session is not None else self.db.Session.begin()) as session:
            validate(session);ids=[]
            for number,amount in enumerate(amounts,1):
                data=dict(document=document,supplier_name=supplier,issue_date=issued,invoice_cents=invoice,number=number,total=total,amount_cents=amount)
                part=Installment(**data,company_id=company,plan_id=plan,record_key=record_key(data),edited=True,source_file='manual:fiscal',raw_json=json.dumps(metadata,ensure_ascii=False),notes='Calculada a partir da nota fiscal; confira os boletos. Sem vencimento/pagamento presumido.')
                session.add(part);session.flush();ids.append(part.id)
            session.add(Decision(company_id=company,field='installment_contract',before='null',after=json.dumps(dict(ids=ids,amounts=amounts,document=document,total=total,current=current,invoice_cents=invoice,source=metadata),ensure_ascii=False),user=self.user,reason='Parcelamento fiscal calculado e cadastrado pelo usuário. Nenhum lançamento futuro ou pagamento presumido.'))
        return dict(ids=ids,current_id=ids[current-1],amounts=amounts)
    def installments(self,company,plan,search=''):
        with self.db.Session() as s:
            self._plan(s,company,plan)
            rows=list(s.scalars(select(Installment).where(Installment.company_id==company,Installment.plan_id==plan,Installment.active==True).order_by(Installment.document,Installment.supplier_name,Installment.issue_date,Installment.number)))
        term=normalize(search)
        return [r for r in rows if not term or term in normalize(r.document+' '+r.supplier_name+' '+str(r.number)+'/'+str(r.total))]

    def import_installments(self,company,plan,path,sheet_name=None):
        records=read_installments(path,sheet_name);digest=hashlib.sha256(Path(path).read_bytes()).hexdigest();self.db.backup('antes_importar_parcelamentos')
        snapshot=self.db.sources/('parcelamentos_'+digest+Path(path).suffix.lower())
        if not snapshot.exists():shutil.copy2(path,snapshot)
        report=dict(imported=0,updated=0,preserved=0,rows=len(records),documents=len({(r['document'],r['supplier_name'],r['issue_date']) for r in records}),issues=[])
        with self.db.Session.begin() as s:
            self._plan(s,company,plan)
            for data in records:
                item=s.scalar(select(Installment).where(Installment.company_id==company,Installment.plan_id==plan,Installment.record_key==data['record_key']))
                if item and item.edited:report['preserved']+=1;continue
                if item:
                    # Updating the spreadsheet must not replace the permanent identity
                    # used by portable exports and create duplicates on another PC.
                    previous=json.loads(item.raw_json or '{}');metadata=json.loads(data['raw_json'] or '{}')
                    for field in ('portable_identity','portable_aliases','scheduled_date','fiscal_record_key','fiscal_company_code'):
                        if field in previous:metadata[field]=previous[field]
                    data['raw_json']=json.dumps(metadata,ensure_ascii=False)
                if item:report['updated']+=1
                else:item=Installment(company_id=company,plan_id=plan);s.add(item);report['imported']+=1
                for key,value in data.items():setattr(item,key,value)
                item.source_file=str(snapshot);item.source_hash=digest
            contracts={}
            for r in records:contracts.setdefault((r['document'],r['supplier_name'],r['issue_date']),[]).append(r)
            for (doc,supplier,issued),parts in contracts.items():
                totals={r['invoice_cents'] for r in parts if r['invoice_cents'] is not None};numbers={r['number'] for r in parts}
                if len(totals)>1:report['issues'].append(f'Documento {doc}: valores de NF diferentes na fonte.')
                if numbers!=set(range(1,max(r['total'] for r in parts)+1)):report['issues'].append(f'Documento {doc}: sequência incompleta na fonte.')
                if len(totals)==1 and sum(r['amount_cents'] for r in parts)!=next(iter(totals)):report['issues'].append(f'Documento {doc}: soma das parcelas difere do valor de NF. Valores originais preservados.')
        report['source_name']=Path(path).name
        report['source_sheet']=records[0]['source_sheet']
        (self.db.directory/f'parcelamentos_importacao-{company}-{plan}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        return report

    def save_installment(self,company,plan,data,identifier=None):
        document=text(data.get('document'));supplier=text(data.get('supplier_name'));number=int(data.get('number',0));total=int(data.get('total',0));amount=money(data.get('amount'))
        if not document or not supplier or not 1<=number<=total or amount is None or amount<=0:raise ValueError('Informe documento, fornecedor, parcela/total e valor positivo.')
        values=dict(document=document,supplier_name=supplier,number=number,total=total,amount_cents=amount,issue_date=parse_date(data.get('issue_date')),paid_date=parse_date(data.get('paid_date')),invoice_cents=money(data.get('invoice')),notes=text(data.get('notes')))
        values['record_key']=record_key(values)
        with self.db.Session.begin() as s:
            self._plan(s,company,plan)
            item=self._scope(s,Installment,company,identifier) if identifier else Installment(company_id=company,plan_id=plan)
            if item.plan_id!=plan:raise ValueError('Parcela de outro plano.')
            if s.scalar(select(Installment.id).where(Installment.company_id==company,Installment.plan_id==plan,Installment.record_key==values['record_key'],Installment.id!=(identifier or -1))):raise ValueError('Esta parcela já está cadastrada.')
            if identifier and any(getattr(item,k)!=values[k] for k in ('document','supplier_name','number','issue_date')):raise ValueError('Para preservar os vínculos, documento, fornecedor, número e emissão não podem mudar. Cadastre outra parcela.')
            for key,value in values.items():setattr(item,key,value)
            item.edited=True;s.add(item);s.flush();return item.id

    def create_installment_contract(self,company,plan,document,supplier,total,amount,issued=None,invoice=None):
        total=int(total);cents=money(amount)
        if not text(document) or not text(supplier) or not 2<=total<=360 or cents is None or cents<=0:raise ValueError('Informe documento, fornecedor, quantidade de 2 a 360 e valor de cada parcela.')
        values=dict(document=text(document),supplier_name=text(supplier),issue_date=parse_date(issued),invoice_cents=money(invoice),total=total,amount_cents=cents)
        with self.db.Session.begin() as s:
            self._plan(s,company,plan);ids=[]
            for number in range(1,total+1):
                data=dict(values,number=number);key=record_key(data)
                if s.scalar(select(Installment.id).where(Installment.company_id==company,Installment.plan_id==plan,Installment.record_key==key)):raise ValueError('Já existe esse parcelamento. Edite as parcelas cadastradas.')
                item=Installment(**data,company_id=company,plan_id=plan,record_key=key,edited=True);s.add(item);s.flush();ids.append(item.id)
            return ids

    def installment_matches(self,company,plan,document,payment_date='',period='',supplier_name='',entry_id=None):
        rows=[r for r in self.installments(company,plan) if document_matches(document,r.document)] if text(document) else []
        with self.db.Session() as s:
            linked={}
            for e in s.scalars(select(Entry).where(Entry.company_id==company,Entry.plan_id==plan,Entry.deleted==False,Entry.installment_id.is_not(None))):
                if e.id==entry_id:continue
                if entry_id:
                    current=self._scope(s,Entry,company,entry_id)
                    if current.group_id and e.group_id==current.group_id:continue
                linked.setdefault(e.installment_id,[]).append(e.id)
        suggested=None;reason=''
        contracts={(r.document,normalize(r.supplier_name),r.issue_date) for r in rows}
        if len(contracts)>1:
            exact=[r for r in rows if normalize(r.supplier_name)==normalize(supplier_name)]
            if len({(r.document,r.issue_date) for r in exact})==1:eligible=exact
            else:eligible=[];reason='Documento encontrado em mais de um parcelamento. Escolha o fornecedor e a parcela.'
        else:eligible=rows
        eligible=[r for r in eligible if r.id not in linked]
        try:day=parse_date(payment_date)
        except ValueError:day=None
        dated=[r for r in eligible if day and r.paid_date==day]
        monthly=[r for r in eligible if period and r.paid_date and r.paid_date.strftime('%Y-%m')==period]
        pending=[r for r in eligible if r.paid_date is None and r.number>=json.loads(r.raw_json or '{}').get('current_number_at_creation',1)]
        hint=document_installment_hint(document)
        hinted=[r for r in eligible if hint and r.number==hint[1] and (not hint[2] or r.total==hint[2])]
        if hint and len(hinted)==1 and (not dated or hinted[0].id in {r.id for r in dated}):
            suggested=hinted[0].id;reason='Parcela indicada no próprio documento. Total de parcelas conferido no cadastro; confirme antes de usar.'
        elif hint:reason='A parcela indicada no documento precisa ser conferida com o cadastro e as datas.'
        elif len(dated)==1:suggested=dated[0].id;reason='Pagamento registrado na mesma data da fonte. Confira antes de usar.'
        elif len(monthly)==1:suggested=monthly[0].id;reason='Uma parcela com pagamento registrado neste mês. Confira a data.'
        elif len(monthly)>1:reason='Há mais de uma parcela paga neste mês. Selecione a parcela correta.'
        elif pending:suggested=min(pending,key=lambda r:r.number).id;reason='Próxima parcela sem pagamento registrado. Sugestão de sequência; confirme antes de usar.'
        elif rows and not reason:reason='Sem parcela disponível sugerida. Veja as datas e os vínculos existentes.'
        return dict(rows=rows,linked=linked,suggested=suggested,reason=reason)
