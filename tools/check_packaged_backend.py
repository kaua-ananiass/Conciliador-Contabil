"""Exercise the packaged service with a temporary, fictional intercompany payment."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_intercompany import IntercompanyTests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('backend', type=Path)
    args = parser.parse_args()
    backend = args.backend.resolve(strict=True)
    fixture = IntercompanyTests()
    fixture.setUp()
    try:
        payload = fixture.relation_payload()

        def call(action, _directory=None, **values):
            request = {'action': action, 'payload': {**fixture.scope, **values}}
            result = subprocess.run(
                [str(backend), '--data-dir', _directory or fixture.tmp.name],
                input=json.dumps(request).encode('utf-8'), capture_output=True,
                timeout=60, cwd=backend.parent,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
            if result.returncode:
                raise RuntimeError(f'Packaged backend exited with {result.returncode}')
            reply = json.loads(result.stdout)
            if not reply.get('ok'):
                raise RuntimeError(reply.get('error', 'Invalid backend response'))
            return reply['data']

        created = call('save_payment', **payload)
        listing = call('list', company=fixture.payer, plan=fixture.payer_plan,
                       workbook=fixture.payer_book)
        assert len(listing['rows']) == 1
        counterpart = listing['rows'][0]['id']
        redirect = call('payment', company=fixture.payer, plan=fixture.payer_plan,
                        id=counterpart, _open_origin=True)['redirect']
        assert (redirect['id'], redirect['company'], redirect['plan']) == (
            created['id'], fixture.c, fixture.p)
        opened = call('payment', id=redirect['id'])
        assert len(opened['parts']) == 3
        assert opened['form']['document'] == payload['form']['document']
        preview = call('payment_preview', company=fixture.payer,
                       plan=fixture.payer_plan, id=counterpart)
        assert 'redirect' not in preview
        assert len(preview['parts']) == 2
        reviewed = call('payment_review', id=created['id'], revision=opened['revision'], reviewed=False)
        assert reviewed['reviewed'] is False
        assert call('payment', id=created['id'])['form']['reviewed'] is False
        call('payment_review', id=created['id'], revision=reviewed['revisions'][str(created['id'])], reviewed=True)
        assert call('payment', id=created['id'])['form']['reviewed'] is True
        with tempfile.TemporaryDirectory() as portable:
            path=str(Path(portable)/'payment.conciliador');destination=str(Path(portable)/'clean')
            call('payment_transfer_export',id=created['id'],path=path)
            preview=call('payment_transfer_preview',_directory=destination,path=path)
            imported=call('payment_transfer_import',_directory=destination,path=path,digest=preview['digest'])
            restored=call('payment',_directory=destination,company=imported['company'],plan=imported['plan'],id=imported['id'])
            assert len(restored['parts'])==3
            assert restored['form']['document']==opened['form']['document']
            assert restored['intercompany']
            month_book=fixture.s.create_workbook(fixture.c,fixture.p,'Novembro','2026-11')
            later=fixture.payload();later['form']['payment_date']='2026-11-14'
            call('save_payment',workbook=month_book,period='2026-11',**later)
            annual=str(Path(portable)/'annual.conciliador');annual_destination=str(Path(portable)/'annual-clean')
            exported=call('payment_transfer_export',range='year',period='2026',path=annual)
            assert exported['payments']==2
            annual_preview=call('payment_transfer_preview',_directory=annual_destination,path=annual)
            annual_import=call('payment_transfer_import',_directory=annual_destination,path=annual,digest=annual_preview['digest'])
            listing=call('list',_directory=annual_destination,company=annual_import['company'],plan=annual_import['plan'],workbook=annual_import['workbook'],all_months=True)
            assert {row['period'] for row in listing['rows']}=={'2026-10','2026-11'}
            assert len(listing['rows'])==2
        print('PASS packaged backend: payment, review, individual and annual portable export/import with linked companies and every selected month; fictional data only.')
    finally:
        fixture.tearDown()


if __name__ == '__main__':
    main()
