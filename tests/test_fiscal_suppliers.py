import unittest
from unittest.mock import MagicMock,patch
from psycopg2 import sql
from aden.fiscal import fiscal_supplier_catalog
class FiscalSupplierTests(unittest.TestCase):
 def test_supplier_catalog_queries_only_incoming_invoice_sources(self):
  from tests.test_fiscal import fiscal_catalog
  connect,con,cursor=self.fixture()
  catalog=[(table.replace('00219','00101'),column) for table,column in fiscal_catalog()]
  cursor.fetchall.side_effect=[[(101,'Empresa','12345678000190')],catalog,[('F:7','FORNECEDOR DEMONSTRACAO','00123456000100',12)]]
  result=fiscal_supplier_catalog({},'pw',101,connect=connect)
  query=str(cursor.execute.call_args.args[0])
  self.assertIn("n.sttipo='E'",query)
  self.assertNotIn('cl00101',query);self.assertNotIn('is00101',query)
  self.assertEqual([s['table'] for s in result['sources']],['wfiscal.isstomador','wfiscal.m00101'])
 def fixture(self,rows=None):
  cursor=MagicMock();cursor.__enter__.return_value=cursor;cursor.fetchone.return_value=('on',);cursor.fetchall.side_effect=[[(101,'Empresa','12345678000190')],rows or [('F:7','FORNECEDOR DEMONSTRACAO','00123456000100',12)]];con=MagicMock();con.cursor.return_value=cursor;return MagicMock(return_value=con),con,cursor
 def test_scoped_readonly_supplier_only_catalog(self):
  connect,con,cursor=self.fixture()
  with patch('aden.fiscal_sources.fiscal_union',return_value=(sql.SQL('SELECT 1'),[101],[],[],[])) as union:
   result=fiscal_supplier_catalog({'host':'server'},'secret','101','12345678000190',connect)
   union.assert_called_once_with(cursor,'101',direction='incoming')
  self.assertEqual(result['suppliers'],[dict(code='7',name='FORNECEDOR DEMONSTRACAO',tax_id='00123456000100',notes_count=12,source='Fiscal')]);self.assertTrue(result['read_only']);self.assertFalse(result['truncated']);con.set_session.assert_called_once_with(readonly=True,autocommit=False);con.rollback.assert_called_once();con.close.assert_called_once();self.assertEqual(cursor.execute.call_args.args[1],[101]);self.assertIn("F:%%",str(cursor.execute.call_args.args[0]));self.assertIn('GROUP BY',str(cursor.execute.call_args.args[0]));self.assertEqual(cursor.execute.call_args_list[1].args[1],(101,))
 def test_company_identity_and_readonly_guards(self):
  for valid_read,tax in [('off','12345678000190'),('on','99999999000199')]:
   connect,con,cursor=self.fixture();cursor.fetchone.return_value=(valid_read,)
   with self.assertRaises(ValueError):fiscal_supplier_catalog({},'pw',101,tax,connect)
   self.assertLess(cursor.execute.call_count,3);con.close.assert_called_once()
  connect,_,_=self.fixture()
  with self.assertRaises(ValueError):fiscal_supplier_catalog({},'pw','101;DROP TABLE x',connect=connect)
  connect.assert_not_called()
 def test_limit_is_explicit_and_connection_errors_hide_password(self):
  connect,con,cursor=self.fixture([('F:7','Fornecedor','',1)]*20001)
  with patch('aden.fiscal_sources.fiscal_union',return_value=(sql.SQL('SELECT 1'),[],[],[],[])):
   result=fiscal_supplier_catalog({},'pw',101,connect=connect)
  self.assertEqual(len(result['suppliers']),20000);self.assertTrue(result['truncated'])
  with self.assertRaises(ValueError) as caught:fiscal_supplier_catalog({},'secret',101,connect=MagicMock(side_effect=RuntimeError('failure secret')))
  self.assertNotIn('secret',str(caught.exception))
if __name__=='__main__':unittest.main()
