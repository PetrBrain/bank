import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from audit.audit_log import AuditLog
from bank.bank import Bank
from client.client import Client
from errors import InvalidOperationError
from models.audit_level import AuditLevel
from models.currency import Currency


class BankAuditTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, 12)
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "audit.jsonl"
        self.log = AuditLog(self.path, clock=lambda: self.now)
        self.bank = Bank(clock=lambda: self.now, audit_log=self.log)
        self.client = Client("Petr", 25, "Man", "", {})
        self.bank.add_client(self.client, "top-secret-password")

    def tearDown(self):
        self.directory.cleanup()

    def test_successful_action(self):
        account = self.bank.open_account(self.client.id, Currency.RUB, 100)
        entry = self.log.entries[-1]
        self.assertEqual((entry.event, entry.level), ("open_account", AuditLevel.INFO))
        self.assertEqual(entry.client_id, self.client.id)
        self.assertEqual(entry.account_number, account.acc)
        self.assertEqual(entry.details, {"success": True, "suspicious": False})

    def test_failed_action_is_logged_and_raised(self):
        with self.assertRaises(InvalidOperationError):
            self.bank.freeze_account("missing")
        entry = self.log.entries[-1]
        self.assertEqual((entry.event, entry.level), ("freeze_account", AuditLevel.ERROR))
        self.assertEqual(entry.account_number, "missing")
        self.assertEqual(entry.details["error_type"], "InvalidOperationError")
        self.assertEqual(entry.message, "account not found")

    def test_night_restriction_is_logged(self):
        self.now = datetime(2026, 1, 1, 3)
        with self.assertRaises(InvalidOperationError):
            self.bank.open_account(self.client.id, Currency.RUB)
        self.assertEqual(self.log.entries[-1].level, AuditLevel.ERROR)
        self.assertEqual(self.client.account_numbers, [])

    def test_failed_logins_and_lockout(self):
        for _ in range(3):
            self.assertFalse(self.bank.authenticate_client(self.client.id, "wrong-password"))
        levels = [entry.level for entry in self.log.filter(event="authenticate_client")]
        self.assertEqual(levels, [AuditLevel.WARNING, AuditLevel.WARNING, AuditLevel.CRITICAL])
        self.assertTrue(self.log.entries[-1].details["suspicious"])
        self.assertEqual(len(self.log), len(self.bank.actions))

    def test_passwords_are_not_logged(self):
        self.bank.authenticate_client(self.client.id, "wrong-password")
        self.bank.authenticate_client(self.client.id, "top-secret-password")
        content = self.path.read_text(encoding="utf-8")
        self.assertNotIn("password", content)
        self.assertNotIn("top-secret", content)

    def test_bank_without_audit_log(self):
        bank = Bank(clock=lambda: self.now)
        client = Client("Anna", 30, "Smith", "", {})
        bank.add_client(client, "secret")
        bank.open_account(client.id, Currency.RUB)
        self.assertIsNone(bank.audit_log)
        self.assertEqual(len(bank.actions), 2)


if __name__ == "__main__":
    unittest.main()
