import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from audit.audit_report import AuditReport
from demo.bank_demo import BankDemo
from models.transaction_status import TransactionStatus


def snapshot(demo):
    return (
        {key: account.get_account_info() for key, account in demo.accounts.items()},
        [(transaction.ID, transaction.status) for transaction in demo.bank.transactions],
        set(demo.bank.clients),
        list(demo.action_log),
        list(demo.queue_log),
    )


class BankDemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = BankDemo()
        output = io.StringIO()
        with redirect_stdout(output):
            cls.demo.fill()
        cls.fill_output = output.getvalue()

    def printed(self, method, *args):
        output = io.StringIO()
        with redirect_stdout(output):
            method(*args)
        return output.getvalue()

    def test_fill_prints_nothing(self):
        self.assertEqual(self.fill_output, "")

    def test_population_sizes(self):
        self.assertTrue(5 <= len(self.demo.bank.clients) <= 10)
        self.assertTrue(10 <= len(self.demo.bank.accounts) <= 15)
        self.assertTrue(30 <= len(self.demo.bank.transactions) <= 50)
        self.assertEqual(len(self.demo.rejected_clients), 1)

    def test_clients_use_stable_ids_from_json(self):
        items = json.loads((self.demo.data_dir / "clients.json").read_text(encoding="utf-8"))
        ids = [item["id"] for item in items]
        self.assertEqual(len(ids), len(set(ids)))
        for value in ids:
            self.assertEqual(UUID(hex=value).version, 4)
        for item in items:
            if item["key"] in self.demo.clients:
                client = self.demo.clients[item["key"]]
                self.assertEqual(client.id, item["id"])
                self.assertIs(self.demo.bank.clients[item["id"]], client)

        another = BankDemo()
        another.add_clients()
        self.assertEqual({key: client.id for key, client in self.demo.clients.items()},
                         {key: client.id for key, client in another.clients.items()})

    def test_client_without_json_id_gets_generated_id(self):
        demo = BankDemo()
        item = {"key": "test", "name": "Petr", "age": 25, "last_name": "Man",
                "patronymic": "", "password": "secret"}
        with patch.object(demo, "_read", return_value=[item]):
            demo.add_clients()
        self.assertEqual(UUID(hex=demo.clients["test"].id).version, 4)

    def test_population_has_erroneous_and_suspicious_transfers(self):
        statuses = {transaction.status for transaction in self.demo.bank.transactions}
        self.assertEqual(statuses, {TransactionStatus.COMPLETED, TransactionStatus.REJECTED})
        report = AuditReport(self.demo.audit_log)
        self.assertTrue(any(entry.details["blocked"] for entry in report.suspicious_operations()))
        self.assertTrue(report.suspicious_actions())
        self.assertTrue(any(outcome.startswith("rejected") for *_, outcome in self.demo.action_log))

    def test_every_transfer_goes_through_queue(self):
        stages = {}
        for _, transaction_id, stage, _ in self.demo.queue_log:
            stages.setdefault(transaction_id, []).append(stage)
        self.assertEqual(set(stages), {transaction.ID for transaction in self.demo.bank.transactions})
        for transaction in self.demo.bank.transactions:
            self.assertEqual(stages[transaction.ID], ["queued", transaction.status.value])
        self.assertEqual(len(self.demo.queue), 0)

    def test_external_transfer_pays_fee(self):
        external = next(transaction for transaction in self.demo.bank.transactions if transaction.ID == "audit-22")
        self.assertEqual(external.status, TransactionStatus.COMPLETED)
        self.assertEqual(str(external.fee), "10.00")

    def test_each_print_method_works_separately(self):
        client = self.demo.scenario["featured_client"]
        calls = (
            (self.demo.print_clients, "Clients:"),
            (self.demo.print_accounts, "Accounts:"),
            (self.demo.print_actions, "Account and security actions:"),
            (self.demo.print_queue, "Transaction queue:"),
            (lambda: self.demo.print_client_accounts(client), "Accounts of Olga Ivanova:"),
            (lambda: self.demo.print_client_history(client), "Transaction history of Olga Ivanova:"),
            (lambda: self.demo.print_suspicious_operations(client), "Suspicious operations of Olga Ivanova:"),
            (self.demo.print_suspicious_operations, "Suspicious operations:"),
            (self.demo.print_suspicious_actions, "Suspicious bank actions:"),
            (self.demo.print_top_clients, "Top-3 clients in RUB:"),
            (self.demo.print_transaction_statistics, "Transaction statistics:"),
            (self.demo.print_total_balance, "Total balance in RUB:"),
        )
        for method, title in calls:
            with self.subTest(title=title):
                output = self.printed(method)
                self.assertTrue(output.startswith(title))
                self.assertGreater(len(output.splitlines()), 0)
        self.assertEqual(len(self.printed(self.demo.print_top_clients).splitlines()), 4)

    def test_printing_does_not_change_demo_state(self):
        before = snapshot(self.demo)
        output = self.printed(self.demo.print_all)
        self.assertIn("Transaction queue:", output)
        self.assertIn("Total balance in RUB:", output)
        self.assertEqual(snapshot(self.demo), before)

    def test_audit_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.jsonl"
            demo = BankDemo(audit_path=path)
            demo.fill()
            self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), len(demo.audit_log))


if __name__ == "__main__":
    unittest.main()
