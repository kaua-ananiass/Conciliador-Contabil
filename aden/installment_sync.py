"""Sincronização explícita por empresa/plano, com gravação atômica e backup."""
import json,hashlib,shutil,uuid,os
from copy import copy
from datetime import datetime
from pathlib import Path
from sqlalchemy import select
from openpyxl import load_workbook
from .models import Installment,Entry

class InstallmentSyncMixin:
    def installment_excel_config(self,company,plan):
        path=self.db.directory/f'parcelamentos_excel-{company}-{plan}.json'
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}

    def bind_installment_excel(self,company,plan,path,sheet):
        from .parcelamentos import installment_sheets
        with self.db.Session() as session:self._plan(session,company,plan)
        target=Path(path).resolve()
        if self.db.sources.resolve() in target.parents:raise ValueError('A cópia de originais é protegida. Escolha o Excel de trabalho.')
        if sheet not in installment_sheets(target):raise ValueError('Selecione uma aba de parcelamentos válida.')
        for config_path in self.db.directory.glob('parcelamentos_excel-*.json'):
            config=json.loads(config_path.read_text(encoding='utf-8'))
            if config_path.name!=f'parcelamentos_excel-{company}-{plan}.json' and Path(config['path']).resolve()==target and config['sheet']==sheet:raise ValueError('Esta aba já está vinculada a outra empresa/plano.')
        config=dict(path=str(target),sheet=sheet,enabled=True,hash=hashlib.sha256(target.read_bytes()).hexdigest())
        (self.db.directory/f'parcelamentos_excel-{company}-{plan}.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
        return config

    def sync_installment_payments(self,company,plan):
        with self.db.Session.begin() as session:
            self._plan(session,company,plan)
            parts=list(session.scalars(select(Installment).where(Installment.company_id==company,Installment.plan_id==plan,Installment.active==True)))
            entries=list(session.scalars(select(Entry).where(Entry.company_id==company,Entry.plan_id==plan,Entry.deleted==False,Entry.installment_id.is_not(None))))
            for part in parts:
                linked=[e for e in entries if e.installment_id==part.id and e.payment_date];days={e.payment_date for e in linked};meta=json.loads(part.raw_json or '{}');previous=part.paid_date
                if len(days)>1:raise ValueError(f'Parcela {part.document} {part.number}/{part.total}: há datas de pagamento diferentes nos lançamentos vinculados.')
                if days:
                    if 'aden_payment_source_date' not in meta:meta['aden_payment_source_date']=previous.isoformat() if previous else None
                    part.paid_date=next(iter(days));meta['aden_payment_managed']=True
                elif meta.pop('aden_payment_managed',False):
                    source=meta.pop('aden_payment_source_date',None)
                    from .domain import parse_date
                    part.paid_date=parse_date(source)
                if previous!=part.paid_date:
                    from .models import Decision
                    session.add(Decision(company_id=company,field='installment_payment',before=json.dumps(str(previous) if previous else None),after=json.dumps(str(part.paid_date) if part.paid_date else None),user=self.user,reason=f'Pagamento da parcela #{part.id} atualizado pelo vínculo do lançamento'))
                part.raw_json=json.dumps(meta,ensure_ascii=False)

    def sync_installment_excel(self,company,plan):
        self.sync_installment_payments(company,plan)
        config=self.installment_excel_config(company,plan)
        if not config.get('enabled'):return 'Excel não vinculado. Use Vincular Excel para manter a planilha atualizada.'
        target=Path(config['path']);sheet_name=config['sheet']
        if not target.exists():raise ValueError('Excel vinculado não encontrado. Os dados estão salvos no Aden; vincule o arquivo novamente.')
        if target.with_name('~$'+target.name).exists():raise ValueError('Feche o Excel vinculado e clique em Sincronizar Excel. Os dados já estão salvos no Aden.')
        from .parcelamentos import read_installments,installment_header
        before=hashlib.sha256(target.read_bytes()).hexdigest()
        if config.get('hash') and config['hash']!=before:raise ValueError('O Excel foi alterado fora do Aden. Importe novamente a aba antes de sincronizar, para preservar essas alterações.')
        try:source=read_installments(target,sheet_name)
        except ValueError as error:
            if str(error)!='Não encontrei parcelas com os oito cabeçalhos da planilha de referência.':raise
            source=[]
        row_by_key={r['record_key']:r['source_row'] for r in source}
        book=load_workbook(target);temporary=target.with_name('.aden-'+uuid.uuid4().hex+'.xlsx');changed=False
        try:
            sheet=book[sheet_name];header,columns=installment_header(sheet);last=max([header]+list(row_by_key.values()));template_row=last
            for part in self.installments(company,plan):
                row=row_by_key.get(part.record_key)
                if row is None:
                    last+=1;row=last;changed=True
                    for col in range(1,sheet.max_column+1):sheet.cell(row,col)._style=copy(sheet.cell(template_row,col)._style)
                values={'data emissao nf':part.issue_date,'numero':part.document,'fornecedor':part.supplier_name,'valor nf':part.invoice_cents/100 if part.invoice_cents is not None else None,'qnt parcela':f'{part.number}/{part.total}','valor parcela':part.amount_cents/100,'pagamento boleto':part.paid_date,'descricao':part.notes}
                for key,value in values.items():
                    cell=sheet.cell(row,columns[key])
                    # Fórmulas existentes são preservadas; pagamento é o campo gerenciado.
                    if cell.data_type=='f' and key!='pagamento boleto':continue
                    old=cell.value.date() if isinstance(cell.value,datetime) else cell.value
                    if old==value:continue
                    cell.value=value;changed=True
                    if key in ('numero','qnt parcela','fornecedor','descricao') and value is not None:cell.data_type='s'
                    if key in ('pagamento boleto','data emissao nf'):cell.number_format='dd/mm/yyyy'
                    if key in ('valor nf','valor parcela'):cell.number_format='#,##0.00'
            if not changed:return 'Excel atualizado: '+target.name+' · '+sheet_name
            from openpyxl.utils.cell import range_boundaries,get_column_letter
            for table in sheet.tables.values():
                mincol,minrow,maxcol,maxrow=range_boundaries(table.ref)
                if minrow==header and last>maxrow:
                    table.ref=f'{get_column_letter(mincol)}{minrow}:{get_column_letter(maxcol)}{last}'
                    if table.autoFilter:table.autoFilter.ref=table.ref
            book.save(temporary)
            if hashlib.sha256(target.read_bytes()).hexdigest()!=before:raise ValueError('O Excel mudou durante a sincronização. Tente novamente.')
            backup=self.db.backups/f'parcelamentos_excel_{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}.xlsx';shutil.copy2(target,backup);os.replace(temporary,target)
            config['hash']=hashlib.sha256(target.read_bytes()).hexdigest();(self.db.directory/f'parcelamentos_excel-{company}-{plan}.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
            return 'Excel atualizado: '+target.name+' · '+sheet_name
        finally:
            book.close()
            if temporary.exists():temporary.unlink()
