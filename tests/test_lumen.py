import io,json,os,tempfile,unittest,urllib.error
from unittest.mock import Mock,patch
from sqlalchemy import select
from aden.database import Database
from aden.service import Service
from aden.models import Company,LumenClient,LumenCompanyLink,Entry,Workbook
from aden import lumen,lumen_credentials as credentials

CONFIG=dict(base_url='https://app.lumentax.com.br/api/v1',tenant_id='11111111-1111-1111-1111-111111111111',client_id='22222222-2222-2222-2222-222222222222',scope='api://fixture/.default',page_size=25,client_secret='secret-fixture')
def customer(identifier=1,tax='12345678000190',name='Cliente teste'):
    return dict(clientId=identifier,taxId=tax,legalName=name,registrationType='CNPJ',status='active',email='fixture@example.test',address={'city':'Cidade teste'})

class LumenTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.db=Database(self.folder.name);self.service=Service(self.db)
        credentials.save(self.folder.name,CONFIG)
        self.company=self.service.create_company('Empresa contábil','12345678000190',seed_rules=False)
        with self.db.Session.begin() as session:session.get(Company,self.company).external_code='101'
    def tearDown(self):self.db.engine.dispose();self.folder.cleanup()
    def sync(self,rows):
        return lumen.synchronize(self.service,lambda config:Mock(all_clients=Mock(return_value=(rows,1))))
    def test_credential_is_encrypted_and_not_returned(self):
        raw=credentials.path(self.folder.name).read_text()
        self.assertNotIn('secret-fixture',raw)
        self.assertEqual(credentials.load(self.folder.name,True)['client_secret'],'secret-fixture')
        self.assertNotIn('client_secret',lumen.status(self.service)['config'])
        credentials.save(self.folder.name,{**CONFIG,'client_secret':''})
        self.assertEqual(credentials.load(self.folder.name,True)['client_secret'],'secret-fixture')
    def test_upsert_exact_identity_and_accounting_data_untouched(self):
        first=self.sync([customer()]);again=self.sync([customer(name='Nome atualizado')])
        self.assertEqual(len(again['clients']),1);self.assertEqual(first['clients'][0]['id'],again['clients'][0]['id'])
        self.assertEqual(again['clients'][0]['name'],'Nome atualizado');self.assertEqual(again['wallet_company_ids'],[self.company])
        with self.db.Session() as session:
            self.assertEqual(session.get(Company,self.company).name,'Empresa contábil')
            self.assertEqual(session.get(Company,self.company).external_code,'101')
            self.assertEqual(list(session.scalars(select(Entry))),[]);self.assertEqual(list(session.scalars(select(Workbook))),[])
    def test_ambiguous_local_document_requires_explicit_selection(self):
        other=self.service.create_company('Outra contábil','12345678000190',seed_rules=False)
        with self.db.Session.begin() as session:session.get(Company,other).external_code='202'
        result=self.sync([customer()]);self.assertEqual(result['wallet_company_ids'],[])
        self.assertEqual(len(result['clients'][0]['candidates']),2)
        linked=lumen.link(self.service,result['clients'][0]['id'],other)
        self.assertEqual(linked['wallet_company_ids'],[other])
        linked=self.sync([customer(name='Atualizado')]);self.assertEqual(linked['wallet_company_ids'],[other])
    def test_unlink_survives_automatic_rematching_and_sync(self):
        result=self.sync([customer()]);lumen.link(self.service,result['clients'][0]['id'],self.company,True)
        self.assertEqual(self.sync([customer()])['wallet_company_ids'],[])
    def test_wrong_document_and_cross_source_link_are_rejected(self):
        result=self.sync([customer()]);other=self.service.create_company('Outra','99999999000199',seed_rules=False)
        with self.db.Session.begin() as session:session.get(Company,other).external_code='444'
        with self.assertRaises(ValueError):lumen.link(self.service,result['clients'][0]['id'],other)
        credentials.save(self.folder.name,{**CONFIG,'client_id':'33333333-3333-3333-3333-333333333333'})
        self.assertEqual(lumen.status(self.service)['clients'],[])
        with self.assertRaises(ValueError):lumen.link(self.service,result['clients'][0]['id'],self.company)
    def test_partial_failure_preserves_cache_and_failed_run_is_visible(self):
        self.sync([customer()])
        def factory(config):return Mock(all_clients=Mock(side_effect=ValueError('Falha de teste')))
        with self.assertRaises(ValueError):lumen.synchronize(self.service,factory)
        result=lumen.status(self.service)
        self.assertEqual(len(result['clients']),1);self.assertEqual(result['wallet_company_ids'],[self.company])
        self.assertEqual(result['last_sync']['status'],'failed')
        self.assertNotIn('secret-fixture',json.dumps(result,default=str))
    def test_explicit_inactive_and_missing_are_different(self):
        self.sync([customer()]);missing=self.sync([])
        self.assertTrue(missing['clients'][0]['missing']);self.assertEqual(missing['wallet_company_ids'],[self.company])
        inactive=customer();inactive['status']='inactive';result=self.sync([inactive])
        self.assertEqual(result['wallet_company_ids'],[])
        self.assertTrue(self.service.companies()[0].active)
    def test_manual_link_is_rechecked_if_document_changes(self):
        result=self.sync([customer()]);lumen.link(self.service,result['clients'][0]['id'],self.company)
        self.assertEqual(self.sync([customer(tax='99999999000199')])['wallet_company_ids'],[])
    def test_concurrent_sync_is_blocked(self):
        lock=self.db.directory/'lumen_sync.lock';lock.touch()
        with self.assertRaisesRegex(ValueError,'andamento'):self.sync([customer()])
        lock.unlink()
    def test_document_moves_between_source_clients_without_duplicate_local_links(self):
        self.sync([customer()])
        result=self.sync([customer(tax='99999999000199'),customer(2)])
        linked=[c for c in result['clients'] if c['company_ids']]
        self.assertEqual([c['external_id'] for c in linked],['2'])

class LumenHTTPTests(unittest.TestCase):
    def client(self):return lumen.Client({**CONFIG,'source_key':'fixture'})
    def test_pagination_is_complete_and_duplicates_or_contract_changes_fail(self):
        client=self.client();client.page=Mock(side_effect=[dict(data=[customer()],pagination=dict(page=1,total=2,totalPages=2)),dict(data=[customer(2,tax='99999999000199')],pagination=dict(page=2,total=2,totalPages=2))])
        rows,pages=client.all_clients();self.assertEqual(len(rows),2);self.assertEqual(pages,2)
        for reply in [dict(data=[customer(),customer()],pagination=dict(page=1,total=2,totalPages=1)),dict(data=[],pagination=dict(page=1,total=2,totalPages=1)),{'items':[]}]:
            client=self.client();client.page=Mock(return_value=reply)
            with self.assertRaises(ValueError):client.all_clients()
    def test_401_refreshes_once_and_token_is_cached(self):
        client=self.client();client.request=Mock(side_effect=[{'access_token':'first','expires_in':3600},urllib.error.HTTPError('https://example.test',401,'Unauthorized',{},None),{'access_token':'second','expires_in':3600},{'data':[]}])
        self.assertEqual(client.page(1),{'data':[]});self.assertEqual(client.access_token(),'second')
        self.assertEqual(client.request.call_count,4)
    def test_429_retry_and_403_no_retry(self):
        client=self.client();response=Mock();response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False);response.read.return_value=b'{}'
        client.opener.open=Mock(side_effect=[urllib.error.HTTPError('https://example.test',429,'limited',{'Retry-After':'0'},None),response])
        with patch('aden.lumen.time.sleep'):self.assertEqual(client.request('https://example.test'),{})
        self.assertEqual(client.opener.open.call_count,2)
        client.opener.open=Mock(side_effect=urllib.error.HTTPError('https://example.test',403,'forbidden',{},None))
        with self.assertRaisesRegex(ValueError,'403'):client.request('https://example.test')
        self.assertEqual(client.opener.open.call_count,1)

class LumenMigrationTests(unittest.TestCase):
    def test_version_7_is_backed_up_and_existing_companies_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            database=Database(folder);service=Service(database);identifier=service.create_company('Cadastro anterior',seed_rules=False)
            with database.engine.begin() as connection:
                for name in ('lumen_company_links','lumen_clients','lumen_sync_runs'):connection.exec_driver_sql('DROP TABLE '+name)
                connection.exec_driver_sql('PRAGMA user_version=7')
            database.engine.dispose();migrated=Database(folder)
            with migrated.engine.connect() as connection:self.assertEqual(connection.exec_driver_sql('PRAGMA user_version').scalar(),8)
            self.assertEqual(Service(migrated).companies()[0].id,identifier)
            self.assertTrue(list(migrated.backups.glob('antes_migracao_v8*')))
            migrated.engine.dispose()
