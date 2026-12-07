import json,tempfile,unittest
from pathlib import Path
from unittest.mock import MagicMock,patch
from aden.alterdata import diagnose,save_profile

class AlterdataTests(unittest.TestCase):
    def test_readonly_and_no_commit(self):
        connect=MagicMock();con=connect.return_value;cur=con.cursor.return_value.__enter__.return_value;cur.fetchone.return_value=('ALTERDATA_PACK','postgres','9.6','on');cur.fetchall.return_value=[('real_schema','real_contas','codigo','text',1)]
        result=diagnose({'host':'127.0.0.1','port':5432,'dbname':'ALTERDATA_PACK','user':'postgres'},'secret-test',connect)
        con.set_session.assert_called_once_with(readonly=True,autocommit=False);self.assertTrue(result['read_only']);self.assertEqual(result['columns'][0]['schema'],'real_schema');con.commit.assert_not_called();con.rollback.assert_called_once();con.close.assert_called_once();self.assertIn('default_transaction_read_only=on',connect.call_args.kwargs['options'])
        statements=[args.args[0] for args in cur.execute.call_args_list];self.assertTrue(all(q.lstrip().startswith('SELECT') for q in statements))
    def test_password_not_saved_or_echoed(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'profile.json';save_profile(path,{'host':'server','password':'secret-test','dbname':'db','user':'me'});self.assertNotIn('secret-test',path.read_text())
        connect=MagicMock(side_effect=RuntimeError('failed secret-test'))
        with self.assertRaises(ValueError) as caught:diagnose({'host':'server','dbname':'db','user':'me'},'secret-test',connect)
        self.assertNotIn('secret-test',str(caught.exception))
    def test_server_must_confirm_readonly(self):
        connect=MagicMock();con=connect.return_value;cur=con.cursor.return_value.__enter__.return_value;cur.fetchone.return_value=('db','user','v','off')
        with self.assertRaises(ValueError):diagnose({'host':'server','dbname':'db','user':'me'},'',connect)
        self.assertEqual(cur.execute.call_count,1);con.close.assert_called_once()

    def test_history_readonly_direction_and_no_guessed_counterpart(self):
        from datetime import datetime
        from aden.alterdata import read_company_history
        connect=MagicMock();connection=connect.return_value;cursor=connection.cursor.return_value.__enter__.return_value;cursor.fetchone.return_value=('on',)
        columns=['idmovimento','idlote','idlotelancamento','dtlancamento','vllancamento','idconta','idcontrapartida','dshistorico','dsdocumento']
        cursor.fetchall.side_effect=[[(c,) for c in columns],[('1','L',1,datetime(2026,9,8),-498.0,'81','Fornecedores',None,'Pgto RENOVADORA PNEUS FUTURA','123'),('2','L',2,datetime(2026,9,8),509.96,'786','Contrapartida',None,'Pgto RENOVADORA PNEUS FUTURA','123')]]
        plan=dict(external_company='101',external_plan='16',company_name='Empresa',plan_name='Plano',accounts=[],read_only=True)
        with patch('aden.alterdata.read_company_plan',return_value=plan):result=read_company_history({'host':'server','dbname':'db','user':'me'},'secret','101','01/01/2026','31/10/2026',connect)
        self.assertEqual([r['side'] for r in result['movements']],['debit','credit']);self.assertEqual(result['movements'][0]['amount_cents'],49800);self.assertEqual(result['movements'][0]['contra_code'],'');connection.commit.assert_not_called();connection.rollback.assert_called_once();connection.set_session.assert_called_once_with(readonly=True,autocommit=False)
        self.assertIn('default_transaction_read_only=on',connect.call_args.kwargs['options']);self.assertEqual(cursor.execute.call_args.args[1],(16,16,__import__('datetime').date(2026,1,1),__import__('datetime').date(2026,11,1)))

    def test_history_password_scrub_and_invalid_company(self):
        from aden.alterdata import read_company_history
        connect=MagicMock(side_effect=RuntimeError('failed secret-history'))
        with patch('aden.alterdata.read_company_plan',return_value={'external_plan':'16'}):
            with self.assertRaises(ValueError) as caught:read_company_history({'host':'server','dbname':'db','user':'me'},'secret-history','101','01/01/2026','31/10/2026',connect)
        self.assertNotIn('secret-history',str(caught.exception))
        connect.reset_mock()
        with self.assertRaises(ValueError):read_company_history({},'secret','101;DROP','01/01/2026','31/10/2026',connect)
        connect.assert_not_called()
