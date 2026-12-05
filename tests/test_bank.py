import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bank.bank import Bank
from client.client import Client
from errors import AccountFrozenError, InvalidOperationError
from models.account_status import AccountStatus
from models.currency import Currency


class BankTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, 12)
        self.bank = Bank(clock=lambda: self.now)
        self.client = Client("Petr", 25, "Man", "", {})
        self.other = Client("Anna", 30, "Smith", "", {})
        self.bank.add_client(self.client, "secret")
        self.bank.add_client(self.other, "other")

    def test_authentication_and_lockout(self):
        self.assertFalse(self.bank.authenticate_client(self.client.id, "bad"))
        self.assertTrue(self.bank.authenticate_client(self.client.id, "secret"))
        for _ in range(3):
            self.assertFalse(self.bank.authenticate_client(self.client.id, "bad"))
        self.assertEqual(self.client.status, "blocked")
        self.assertFalse(self.bank.authenticate_client(self.client.id, "secret"))
        self.assertEqual(len(self.bank.suspicious_actions), 4)
        with self.assertRaises(InvalidOperationError):
            self.bank.open_account(self.client.id, Currency.RUB)

    def test_accounts_and_ranking(self):
        account = self.bank.open_account(self.client.id, Currency.RUB, 100)
        self.bank.open_account(self.other.id, Currency.RUB, 200)
        self.bank.open_account(self.client.id, Currency.USD, 500)
        self.assertEqual(self.client.account_numbers[0], account.acc)
        self.assertEqual(self.bank.get_total_balance(Currency.RUB), Decimal("300"))
        self.assertEqual(self.bank.get_clients_ranking(Currency.RUB)[0], (self.other, Decimal("200")))
        self.bank.freeze_account(account.acc)
        self.assertEqual(self.bank.search_accounts(status=AccountStatus.FROZEN), [account])
        with self.assertRaises(AccountFrozenError):
            account.deposit(1)
        self.bank.unfreeze_account(account.acc)
        with self.assertRaises(InvalidOperationError):
            self.bank.close_account(account.acc)
        empty = self.bank.open_account(self.client.id, Currency.RUB)
        self.bank.close_account(empty.acc)
        self.assertEqual(empty.status, AccountStatus.CLOSED)
        with self.assertRaises(InvalidOperationError):
            self.bank.unfreeze_account(empty.acc)

    def test_night_boundaries(self):
        account = self.bank.open_account(self.client.id, Currency.RUB)
        for hour in (0, 4):
            self.now = datetime(2026, 1, 1, hour, 59)
            with self.assertRaises(InvalidOperationError):
                self.bank.deposit(account.acc, 1)
            with self.assertRaises(InvalidOperationError):
                self.bank.freeze_account(account.acc)
            with self.assertRaises(InvalidOperationError):
                self.bank.authenticate_client(self.client.id, "secret")
        self.now = datetime(2026, 1, 1, 5)
        self.bank.deposit(account.acc, 1)
        self.assertTrue(self.bank.authenticate_client(self.client.id, "secret"))

    def test_bank_operations_do_not_add_account_attributes(self):
        account = self.bank.open_account(self.client.id, Currency.RUB, 100)
        self.assertNotIn("_operation_guard", vars(account))
        self.now = datetime(2026, 1, 1, 0)
        with self.assertRaises(InvalidOperationError):
            self.bank.deposit(account.acc, 10)
        with self.assertRaises(InvalidOperationError):
            self.bank.withdraw(account.acc, 10)
        self.assertEqual(account.get_account_info()["balance"], Decimal("100"))
        self.now = datetime(2026, 1, 1, 5)
        self.bank.deposit(account.acc, 10)
        self.bank.withdraw(account.acc, 10)
        self.assertEqual(account.get_account_info()["balance"], Decimal("100"))

    def test_invalid_or_duplicate_client(self):
        with self.assertRaises(InvalidOperationError):
            self.bank.add_client(self.client, "secret")
        with self.assertRaises(InvalidOperationError):
            self.bank.open_account("unknown", Currency.RUB)
        with self.assertRaises(InvalidOperationError):
            self.bank.get_total_balance("RUB")


if __name__ == "__main__":
    unittest.main()