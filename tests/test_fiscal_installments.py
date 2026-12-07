import os,unittest,json
from datetime import date
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from sqlalchemy import select,event
from aden.models import Installment,Decision
from aden.parcelamentos import calculated_installments,suggest_installment_count
from aden.fiscal_installments_ui import FiscalInstallmentDialog
from aden.ui import MainWindow,EntryDialog
from tests import test_history_suggestions as fixture

def fiscal_note():
    return dict(number='123',supplier='Fornecedor do fiscal',amount_cents=121794,issue_date=date(2026,10,1),source_table='wfiscal.m00101',source='Notas Fiscais e Produtos · Entrada',id='42',record_key='wfiscal.m00101:42',fiscal_company_code='101',cancelled='N',series='1')

class CalculationTests(unittest.TestCase):
    def test_example_exact_sum_and_current_boleto_preserved(self):
        self.assertEqual(suggest_installment_count(121794,30449),4)
        amounts=calculated_installments(121794,30449,4,1)
        self.assertEqual(amounts,[30449,30449,30449,30447]);self.assertEqual(sum(amounts),121794)
        last=calculated_installments(121794,30449,4,4);self.assertEqual(last[3],30449);self.assertEqual(sum(last),121794)
        self.assertEqual(calculated_installments(120000,30000,4),[30000]*4)
    def test_ambiguous_ratio_requires_quantity_and_invalid_schedules_fail(self):
        self.assertIsNone(suggest_installment_count(100000,30000));self.assertIsNone(suggest_installment_count(100000,100000));self.assertIsNone(suggest_installment_count(100000,None))
        for args in [(100000,30000,1,1),(100000,30000,361,1),(100000,30000,4,5),(10000,9000,3,1),(10000,11000,2,1),(10000.0,1000,10,1)]:
            with self.assertRaises(ValueError):calculated_installments(*args)

class FiscalContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.HistorySuggestionTests.setUpClass()
    def setUp(self):self.case=fixture.HistorySuggestionTests();self.case.setUp();self.s=self.case.s;self.db=self.case.db;self.c=self.case.c;self.p=self.case.p
    def tearDown(self):self.case.tearDown()
    def test_contract_is_reference_only_audited_and_next_sequence_available(self):
        result=self.s.create_fiscal_installment_contract(self.c,self.p,fiscal_note(),4,1,30449);parts=self.s.installments(self.c,self.p)
        self.assertEqual([p.amount_cents for p in parts],[30449,30449,30449,30447]);self.assertTrue(all(p.paid_date is None for p in parts));self.assertEqual(self.s.entries(self.c),[])
        self.assertEqual(json.loads(parts[0].raw_json)['fiscal_record_key'],'wfiscal.m00101:42')
        with self.db.Session() as session:self.assertEqual(len(list(session.scalars(select(Decision).where(Decision.field=='installment_contract')))),1)
        self.s.save_entry(self.c,self.p,dict(period='2026-10',document='123',amount='304,49',installment_id=result['current_id']))
        self.assertEqual(self.s.installment_matches(self.c,self.p,'123')['suggested'],result['ids'][1])
        with self.assertRaisesRegex(ValueError,'Já existe'):self.s.create_fiscal_installment_contract(self.c,self.p,fiscal_note(),4,1,30449,'Alias diferente')
        self.assertEqual(len(self.s.installments(self.c,self.p)),4)
    def test_current_number_two_does_not_assume_previous_payment(self):
        result=self.s.create_fiscal_installment_contract(self.c,self.p,fiscal_note(),4,2,30449)
        self.assertEqual(self.s.installment_matches(self.c,self.p,'123')['suggested'],result['ids'][1])
        self.s.save_entry(self.c,self.p,dict(period='2026-10',document='123',amount='304,49',installment_id=result['current_id']))
        self.assertEqual(self.s.installment_matches(self.c,self.p,'123')['suggested'],result['ids'][2]);self.assertIsNone(self.s.installments(self.c,self.p)[0].paid_date)
    def test_wrong_company_cancelled_or_invalid_values_do_not_create(self):
        for note in (dict(fiscal_note(),fiscal_company_code='220'),dict(fiscal_note(),cancelled='S'),dict(fiscal_note(),number_range=True)):
            with self.assertRaises(ValueError):self.s.create_fiscal_installment_contract(self.c,self.p,note,4,1,30449)
        with self.assertRaises(ValueError):self.s.create_fiscal_installment_contract(self.c,self.p,fiscal_note(),20,1,30449)
        self.assertEqual(self.s.installments(self.c,self.p),[]);self.assertEqual(self.s.entries(self.c),[])
    def test_insert_failure_rolls_back_every_part_and_audit(self):
        count=[0]
        def fail(connection,cursor,statement,parameters,context,executemany):
            if statement.startswith('INSERT INTO installments'):
                count[0]+=1
                if count[0]==2:raise RuntimeError('Falha simulada')
        event.listen(self.db.engine,'before_cursor_execute',fail)
        try:
            with self.assertRaises(RuntimeError):self.s.create_fiscal_installment_contract(self.c,self.p,fiscal_note(),4,1,30449)
        finally:event.remove(self.db.engine,'before_cursor_execute',fail)
        self.assertEqual(self.s.installments(self.c,self.p),[])
        with self.db.Session() as session:self.assertEqual(list(session.scalars(select(Decision).where(Decision.field=='installment_contract'))),[])
    def test_ui_compare_create_link_and_save_preserves_boleto(self):
        window=MainWindow(self.s);dialog=EntryDialog(window);dialog.inputs['document'].setText('123');dialog.inputs['amount'].setText('304,49');helper=dialog.fiscal_installments
        self.assertFalse(helper.button.isEnabled());helper.set_note(fiscal_note());self.assertTrue(helper.button.isEnabled());self.assertIn('4 vezes',helper.status.text())
        def create():
            popup=QApplication.activeModalWidget();popup.create_contract()
        QTimer.singleShot(0,create);helper.open()
        self.assertIsNotNone(dialog.installment_id);self.assertEqual(dialog.inputs['amount'].text(),'304,49');self.assertIn('Parcelamento 1/4',dialog.inputs['description'].text());self.assertEqual(len(self.s.installments(self.c,self.p)),4);self.assertEqual(self.s.entries(self.c),[])
        dialog.save();self.assertIsNotNone(dialog.saved_id);entry=self.s.entry(self.c,dialog.saved_id);self.assertEqual(entry.amount_cents,30449);self.assertEqual(len(self.s.entries(self.c)),1);dialog.close();window.close()
    def test_ui_interest_uses_principal_and_document_change_invalidates_note(self):
        window=MainWindow(self.s);dialog=EntryDialog(window);dialog.inputs['document'].setText('123');dialog.inputs['amount'].setText('310,49');dialog.has_interest.setChecked(True);dialog.principal_input.setText('304,49');helper=dialog.fiscal_installments;helper.set_note(fiscal_note())
        self.assertEqual(helper.boleto_value(),30449);preview=FiscalInstallmentDialog(helper);self.assertEqual(preview.quantity.value(),4);self.assertEqual(preview.grid.item(3,1).text(),'304,47');preview.reject()
        dialog.inputs['document'].setText('456');self.assertIsNone(helper.note);self.assertFalse(helper.button.isEnabled());self.assertEqual(dialog.inputs['amount'].text(),'310,49');self.assertEqual(self.s.installments(self.c,self.p),[]);dialog.close();window.close()
    def test_refreshing_same_note_does_not_interrupt_contract_creation(self):
        window=MainWindow(self.s);dialog=EntryDialog(window);dialog.inputs['document'].setText('123');dialog.inputs['amount'].setText('304,49');helper=dialog.fiscal_installments;helper.set_note(dict(fiscal_note(),name_match='Nome semelhante'));preview=FiscalInstallmentDialog(helper)
        helper.set_note(fiscal_note());preview.create_contract();self.assertIsNotNone(preview.created);self.assertEqual(len(self.s.installments(self.c,self.p)),4);preview.close();dialog.close();window.close()

if __name__=='__main__':unittest.main()
