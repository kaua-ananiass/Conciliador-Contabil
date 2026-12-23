"""Check overlapping company exports through the frozen backend; fictional data only."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tests.test_intercompany import IntercompanyTests


def main():
    parser=argparse.ArgumentParser();parser.add_argument('backend',type=Path)
    backend=parser.parse_args().backend.resolve(strict=True)
    fixture=IntercompanyTests();fixture.setUp()
    try:
        def call(directory,action,**values):
            request=dict(action=action,payload={**fixture.scope,**values})
            process=subprocess.run([str(backend),'--data-dir',str(directory)],input=json.dumps(request).encode('utf-8'),
                capture_output=True,timeout=60,cwd=backend.parent,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            assert process.returncode==0,process.returncode
            result=json.loads(process.stdout);assert result.get('ok'),result.get('error')
            return result['data']
        linked=fixture.relation_payload()
        call(fixture.tmp.name,'save_payment',**linked)
        own=fixture.payload();own['form'].update(document='EXEMPLO-LOCAL',amount='100,00')
        own['parts']=[dict(side='debit',code='789',amount='100,00'),dict(side='credit',code='131',amount='100,00')]
        call(fixture.tmp.name,'save_payment',company=fixture.payer,plan=fixture.payer_plan,workbook=fixture.payer_book,**own)
        with tempfile.TemporaryDirectory() as temporary:
            temporary=Path(temporary);files=[]
            for label,company,plan in [('owner',fixture.c,fixture.p),('payer',fixture.payer,fixture.payer_plan)]:
                path=temporary/(label+'.conciliador')
                call(fixture.tmp.name,'payment_transfer_export',company=company,plan=plan,range='month',period='2026-10',path=str(path))
                assert json.loads(path.read_text(encoding='utf-8'))['version']==3
                files.append(path)
            for label,order in [('forward',files),('reverse',list(reversed(files)))]:
                destination=temporary/label;inserted=0
                for path in order:
                    preview=call(destination,'payment_transfer_preview',path=str(path))
                    result=call(destination,'payment_transfer_import',path=str(path),digest=preview['digest'])
                    inserted+=result['imported_parts']
                assert inserted==6 and result['reused_parts']==4
                from aden.database import Database
                from aden.models import Entry
                from sqlalchemy import select
                db=Database(destination)
                try:
                    with db.Session() as session:
                        rows=list(session.scalars(select(Entry).where(Entry.deleted==False)))
                        peers=[r for r in rows if json.loads(r.formulas_json or '{}').get('intercompany_source')]
                        assert len(rows)==6 and len(peers)==1
                        peer=peers[0]
                        assert sum(r.amount_cents for r in rows if r.company_id==peer.company_id and r.credit=='131')==20150
                finally:db.engine.dispose()
        print('PASS frozen backend: both import orders preserve one counterpart and exact totals; portable format 3; fictional data only.')
    finally:fixture.tearDown()


if __name__=='__main__':main()
