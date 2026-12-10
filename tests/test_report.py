import csv
import json
import sys
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from matplotlib.figure import Figure

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from audit.audit_log import AuditLog
from audit.risk_analyzer import RiskAnalyzer
from bank.bank import Bank
from client.client import Client
from models.currency import Currency
from models.transaction_type import TransactionType
from report.report import ReportBuilder
from transaction.transaction import Transaction
from transaction.transaction_processor import TransactionProcessor


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, 12, 0)
        self.bank = Bank(clock=lambda: self.now)
        self.client = Client('Анна', 30, 'Смит', '', {'email': 'anna@example.com'}, client_id='test-id')
        self.bank.add_client(self.client, 'secret')
        self.account = self.bank.open_account(self.client.id, Currency.RUB, Decimal('1000.00'))
        self.account.deposit(Decimal('500.00'))
        self.directory = tempfile.TemporaryDirectory()
        self.export_dir = Path(self.directory.name) / 'exports'
        self.report = ReportBuilder(self.bank, export_dir=self.export_dir)

    def tearDown(self):
        self.directory.cleanup()

    def test_client_report_contains_client_and_balance_history(self):
        report = self.report.client_report('test-id')
        self.assertEqual(report['client'][0]['name'], 'Анна')
        self.assertEqual(report['client'][0]['account_numbers'], [self.account.acc])
        self.assertEqual([row['operation'] for row in report['balance_history']], ['open', 'deposit'])
        self.assertEqual(report['balance_history'][-1]['balance_after'], '1500.00')

    def test_to_text_lists_every_section(self):
        text = ReportBuilder.to_text(self.report.client_report('test-id'))
        self.assertIn('client:', text)
        self.assertIn('name=Анна', text)
        self.assertIn('balance_history:', text)
        self.assertIn('operation=deposit', text)

    def test_exports_client_report_to_json_and_csv(self):
        report = self.report.client_report('test-id')
        json_path = self.report.export_to_json(report, 'client_test-id')
        client_csv, history_csv = self.report.export_to_csv(report, 'client_test-id')

        with json_path.open(encoding='utf-8') as file:
            self.assertEqual(json.load(file), report)
        with client_csv.open(encoding='utf-8', newline='') as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['age'], '30')
        self.assertEqual(json.loads(rows[0]['contacts']), self.client.contacts)
        self.assertEqual(json.loads(rows[0]['account_numbers']), self.client.account_numbers)
        with history_csv.open(encoding='utf-8', newline='') as file:
            self.assertEqual([row['operation'] for row in csv.DictReader(file)], ['open', 'deposit'])

    def test_csv_skips_empty_section(self):
        client = Client('Борис', 40, 'Иванов', '', {}, client_id='no-accounts')
        self.bank.add_client(client, 'secret')
        paths = self.report.export_to_csv(self.report.client_report('no-accounts'), 'client_no-accounts')
        self.assertEqual([path.name for path in paths], ['client_no-accounts_client.csv'])
        self.assertFalse((self.export_dir / 'client_no-accounts_balance_history.csv').exists())

    def test_bank_report_sections(self):
        boris = Client('Борис', 40, 'Иванов', '', {}, client_id='boris')
        self.bank.add_client(boris, 'secret')
        boris_rub = self.bank.open_account(boris.id, Currency.RUB, Decimal('300.00'))
        self.bank.open_account(boris.id, Currency.USD, Decimal('100.00'))
        processor = TransactionProcessor(self.bank.accounts, clock=lambda: datetime(2026, 1, 1, 12, 0))
        for transaction_id, amount in (('t1', '200.00'), ('t2', '1000.00')):
            transaction = Transaction(transaction_id, TransactionType.INTERNAL, Decimal(amount), Currency.RUB,
                                      self.account.acc, boris_rub.acc)
            self.bank.transactions.append(transaction)
            processor.process(transaction)

        report = self.report.bank_report()

        self.assertEqual(report['totals'], [
            {'currency': 'RUB', 'accounts': 2, 'total_balance': '1800.00'},
            {'currency': 'USD', 'accounts': 1, 'total_balance': '100.00'},
        ])
        self.assertEqual([row['balance'] for row in report['accounts']], ['1300.00', '500.00', '100.00'])
        self.assertEqual(report['transactions'], [
            {'status': 'completed', 'currency': 'RUB', 'count': 1, 'amount': '200.00', 'fees': '0'},
            {'status': 'rejected', 'currency': 'RUB', 'count': 1, 'amount': '1000.00', 'fees': '0'},
        ])
        self.assertEqual(report['top_clients'], [
            {'client_id': 'test-id', 'name': 'Анна Смит', 'currency': 'RUB', 'balance': '1300.00'},
            {'client_id': 'boris', 'name': 'Борис Иванов', 'currency': 'RUB', 'balance': '500.00'},
        ])
        with self.report.export_to_json(report, 'bank').open(encoding='utf-8') as file:
            self.assertEqual(json.load(file), report)
        self.assertEqual(len(self.report.export_to_csv(report, 'bank')), 4)

    def test_bank_report_works_at_night_without_bank_actions(self):
        self.now = datetime(2026, 1, 1, 2, 0)
        actions = len(self.bank.actions)
        report = self.report.bank_report(top_count=1)
        self.assertEqual(report['totals'], [{'currency': 'RUB', 'accounts': 1, 'total_balance': '1500.00'}])
        self.assertEqual(len(report['top_clients']), 1)
        self.assertEqual(len(self.bank.actions), actions)

    def test_bank_report_rejects_invalid_top_count(self):
        for top_count in (-1, 1.5, True):
            with self.subTest(top_count=top_count), self.assertRaises(ValueError):
                self.report.bank_report(top_count=top_count)

    def test_risk_report_sections(self):
        clock = lambda: self.now
        audit_log = AuditLog(clock=clock)
        bank = Bank(clock=clock, audit_log=audit_log)
        for client_id in ('anna', 'boris'):
            bank.add_client(Client('Анна', 30, 'Смит', '', {}, client_id=client_id), 'secret')
        sender = bank.open_account('anna', Currency.RUB, Decimal('300000.00'))
        receiver = bank.open_account('boris', Currency.RUB, Decimal('0.00'))
        processor = TransactionProcessor(bank.accounts, clock=clock, risk_analyzer=RiskAnalyzer(clock=clock),
                                         audit_log=audit_log)
        for transaction_id, amount in (('t1', '120000.00'), ('t2', '100.00')):
            processor.process(Transaction(transaction_id, TransactionType.INTERNAL, Decimal(amount), Currency.RUB,
                                          sender.acc, receiver.acc))
        for _ in range(3):
            bank.authenticate_client('boris', 'wrong')

        report = ReportBuilder(bank, export_dir=self.export_dir).risk_report()

        self.assertEqual(report['suspicious_operations'], [
            {'timestamp': '2026-01-01T12:00:00', 'transaction_id': 't1', 'client_id': 'anna',
             'risk_level': 'high', 'blocked': True, 'factors': ['large_amount', 'new_receiver']},
            {'timestamp': '2026-01-01T12:00:00', 'transaction_id': 't2', 'client_id': 'anna',
             'risk_level': 'medium', 'blocked': False, 'factors': ['new_receiver']},
        ])
        self.assertEqual(report['suspicious_actions'], [
            {'timestamp': '2026-01-01T12:00:00', 'event': 'authenticate_client', 'client_id': 'boris'},
        ])
        self.assertEqual(report['client_risk'], [
            {'client_id': 'anna', 'operations': 2, 'risk_level': 'high', 'blocked': 1, 'suspicious_actions': 0,
             'factors': {'new_receiver': 2, 'large_amount': 1}},
            {'client_id': 'boris', 'operations': 0, 'risk_level': 'low', 'blocked': 0, 'suspicious_actions': 1,
             'factors': {}},
        ])
        self.assertEqual(report['errors'], [{'error_type': 'SuspiciousOperationError', 'count': 1}])
        with self.report.export_to_json(report, 'risk').open(encoding='utf-8') as file:
            self.assertEqual(json.load(file), report)
        self.assertEqual(len(self.report.export_to_csv(report, 'risk')), 4)
        self.assertCharts(self.report.save_charts(report, 'risk'),
                          ['risk_suspicious_operations.png', 'risk_errors.png'])

    def test_save_charts_for_client_report(self):
        paths = self.report.save_charts(self.report.client_report('test-id'), 'client')
        self.assertCharts(paths, ['client_balance_history.png'])

    def test_save_charts_for_bank_report(self):
        paths = self.report.save_charts(self.report.bank_report(), 'bank')
        self.assertCharts(paths, ['bank_accounts.png', 'bank_top_clients.png'])

    def test_save_charts_skips_empty_sections(self):
        report = {'balance_history': [], 'accounts': [], 'totals': [{'currency': 'RUB', 'total_balance': '0'}]}
        self.assertEqual(self.report.save_charts(report, 'empty'), [])
        self.assertFalse(self.export_dir.exists())

    def test_pie_skips_non_positive_values(self):
        self.assertFalse(ReportBuilder._pie(Figure().add_subplot(), {'a': 0, 'b': Decimal('-1')}, 'title'))

    def test_bar_keeps_clients_with_same_name(self):
        axes = Figure().add_subplot()
        ReportBuilder._bar(axes, ['Анна Смит', 'Анна Смит'], [Decimal('1'), Decimal('2')], 'title')
        self.assertEqual([bar.get_height() for bar in axes.patches], [1.0, 2.0])

    def test_balance_history_legend_shows_currency(self):
        axes = Figure().add_subplot()
        ReportBuilder._balance_history_chart(axes, self.report.client_report('test-id')['balance_history'])
        self.assertEqual([text.get_text() for text in axes.get_legend().get_texts()], [f'{self.account.acc} (RUB)'])

    def assertCharts(self, paths, names):
        self.assertEqual([path.name for path in paths], names)
        for path in paths:
            with path.open('rb') as file:
                self.assertEqual(file.read(8), b'\x89PNG\r\n\x1a\n')

    def test_risk_report_requires_audit_log(self):
        with self.assertRaises(ValueError):
            self.report.risk_report()

    def test_unknown_client_does_not_create_export_directory(self):
        with self.assertRaises(KeyError):
            self.report.export_to_json(self.report.client_report('missing'), 'client_missing')
        self.assertFalse(self.export_dir.exists())


if __name__ == '__main__':
    unittest.main()
