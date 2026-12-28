from pathlib import Path
from tests.test_desktop_api import DesktopAPITests


class PaymentReportTests(DesktopAPITests):
    def test_report_counts_payment_once_without_summing_multiple_parts(self):
        self.call('save_payment',**self.payload())
        report=self.call('payment_report')
        self.assertEqual(report['total'],10150)
        self.assertEqual(report['count'],1)
        self.assertEqual(len(report['suppliers']),1)
        self.assertEqual(report['suppliers'][0]['total'],10150)
        self.assertEqual(sum(row['total'] for row in report['daily']),10150)

    def test_filters_and_invalid_dates(self):
        self.call('save_payment',**self.payload())
        report=self.call('payment_report',date_from='2027-01-01')
        self.assertEqual(report['count'],0)
        self.assertEqual(self.call('payment_report',search='does-not-exist')['total'],0)
        with self.assertRaises(ValueError):self.call('payment_report',date_from='2026-11-01',date_to='2026-10-01')
        with self.assertRaises(ValueError):self.call('payment_report',date_from='invalid')

    def test_export_is_escaped_complete_and_read_only(self):
        payload=self.payload();payload['form']['supplier_name']='<script>alert(1)</script>'
        self.call('save_payment',**payload)
        before=[(row.id,row.revision) for row in self.s.entries(self.c)]
        destination=Path(self.tmp.name).parent/(Path(self.tmp.name).name+'-report.html')
        try:
            result=self.call('payment_report_export',path=str(destination))
            text=destination.read_text(encoding='utf-8')
            self.assertEqual(result['count'],1)
            self.assertIn('&lt;script&gt;',text)
            self.assertNotIn('<script>',text)
            self.assertIn('101,50',text)
            self.assertIn('@media print',text)
            self.assertEqual(before,[(row.id,row.revision) for row in self.s.entries(self.c)])
        finally:destination.unlink(missing_ok=True)

    def test_export_rejects_internal_paths_and_wrong_format(self):
        with self.assertRaises(ValueError):self.call('payment_report_export',path=str(Path(self.tmp.name)/'report.html'))
        with self.assertRaises(ValueError):self.call('payment_report_export',path=str(Path(self.tmp.name)/'report.exe'))
