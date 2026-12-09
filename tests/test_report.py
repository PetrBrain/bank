import csv
import json
import sys
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from bank.bank import Bank
from client.client import Client
from models.currency import Currency
from report.report import ReportBuilder


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.bank = Bank(clock=lambda: datetime(2026, 1, 1, 12, 0))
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

    def test_unknown_client_does_not_create_export_directory(self):
        with self.assertRaises(KeyError):
            self.report.export_to_json(self.report.client_report('missing'), 'client_missing')
        self.assertFalse(self.export_dir.exists())


if __name__ == '__main__':
    unittest.main()
