from pathlib import Path
from aden.database import Database
from aden.service import Service
from aden.desktop_api import handle
import sys,uuid
folder=Path(sys.argv[1]);db=Database(folder);s=Service(db);c=s.create_company('EMPRESA BETA DEMONSTRACAO LTDA',seed_rules=False);p=s.plans(c)[0].id;b=s.create_workbook(c,p,'Pagamentos de outubro','2026-10')
for code,name in [('81','FORNECEDORES'),('274','JUROS DE MORA'),('786','EMPRÉSTIMOS ENTRE PARTES RELACIONADAS'),('131','BANCO DO BRASIL')]:s.save_account(c,p,dict(code=code,description=name,verified=True,kind='analitica'))
other=s.create_company('POSTO EMPRESA ALFA LTDA',seed_rules=False)
from aden.models import Company
with db.Session.begin() as session:session.get(Company,c).external_code='101'
db.engine.dispose()
handle(folder,dict(action='save_payment',payload=dict(company=c,plan=p,workbook=b,period='2026-10',request_id=str(uuid.uuid4()),form=dict(payment_date='02/10/2026',supplier_name='FORNECEDOR DEMONSTRACAO',document='158247',description='PARCELA 1/3',bank_name='BB EMPRESA ALFA',amount='10.150,00',reviewed=True),parts=[dict(side='debit',code='81',amount='10.000,00'),dict(side='debit',code='274',amount='150,00',name='JUROS DE MORA'),dict(side='credit',code='786',amount='10.150,00')])))
print(folder)
