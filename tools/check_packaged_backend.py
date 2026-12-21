"""Exercise the packaged service with a temporary, fictional intercompany payment."""
import argparse
import json
import subprocess
import sys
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

        def call(action, **values):
            request = {'action': action, 'payload': {**fixture.scope, **values}}
            result = subprocess.run(
                [str(backend), '--data-dir', fixture.tmp.name],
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
        print('PASS packaged backend: save, list, origin navigation, reopen, preview and review toggle; temporary fictional data only.')
    finally:
        fixture.tearDown()


if __name__ == '__main__':
    main()
