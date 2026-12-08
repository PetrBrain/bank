import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from bank.bank import Bank
from client.client import Client
from report.report import ReportBuilder


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.bank = Bank()
        self.client = Client('Анна', 30, 'Смит', '', {'email': 'anna@example.com'}, client_id='test-id')
        self.client.account_numbers.append('123')
        self.bank.clients[self.client.id] = self.client
        self.report = ReportBuilder(self.bank)

    def test_exports_client_to_json_and_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            export_dir = Path(directory) / 'exports'
            with patch('report.report.EXPORT_DIR', export_dir):
                self.report.client('test-id', 'exp_json')
                self.report.client('test-id', 'exp_csv')
            with (export_dir / 'client_test-id.json').open(encoding='utf-8') as file:
                self.assertEqual(json.load(file), vars(self.client))
            with (export_dir / 'client_test-id.csv').open(encoding='utf-8', newline='') as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['name'], 'Анна')
            self.assertEqual(rows[0]['age'], '30')
            self.assertEqual(json.loads(rows[0]['contacts']), self.client.contacts)
            self.assertEqual(json.loads(rows[0]['account_numbers']), self.client.account_numbers)

    def test_unknown_client_does_not_create_export_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            export_dir = Path(directory) / 'exports'
            with patch('report.report.EXPORT_DIR', export_dir):
                for action in ('exp_json', 'exp_csv'):
                    with self.subTest(action=action), self.assertRaises(KeyError):
                        self.report.client('missing', action)
            self.assertFalse(export_dir.exists())


if __name__ == '__main__':
    unittest.main()