import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from account.bank_account import BankAccount
from client.client import Client
from errors import AccountClosedError, AccountFrozenError, InvalidOperationError
from models.account_status import AccountStatus
from models.currency import Currency


class BankAccountTest(unittest.TestCase):
    def setUp(self):
        self.account = BankAccount(Client("Petr", 25, "Man", "", {}), 1000, AccountStatus.ACTIVE, Currency.RUB,
                                   d_limit=Decimal("100"))

    def balance(self):
        return self.account.get_account_info()["balance"]

    def test_validate_deposit_does_not_change_balance(self):
        self.assertEqual(self.account.validate_deposit(100), Decimal("100"))
        self.assertEqual(self.balance(), Decimal("1000"))
        for amount in (0, -1, 101, "10"):
            with self.subTest(amount=amount), self.assertRaises(InvalidOperationError):
                self.account.validate_deposit(amount)
        self.account.status = AccountStatus.FROZEN
        with self.assertRaises(AccountFrozenError):
            self.account.validate_deposit(10)
        self.account.status = AccountStatus.CLOSED
        with self.assertRaises(AccountClosedError):
            self.account.validate_deposit(10)
        self.assertEqual(self.balance(), Decimal("1000"))

    def test_cancel_withdrawal_ignores_limits_status_and_hours(self):
        self.account = BankAccount(self.account.owner, 1000, AccountStatus.ACTIVE, Currency.RUB,
                                   d_limit=Decimal("100"), clock=lambda: datetime(2026, 1, 1, 3))
        self.account.status = AccountStatus.FROZEN
        self.account.cancel_withdrawal(Decimal("500"))
        self.assertEqual(self.balance(), Decimal("1500"))
        for amount in (0, -1, "10"):
            with self.subTest(amount=amount), self.assertRaises(InvalidOperationError):
                self.account.cancel_withdrawal(amount)

    def test_account_without_clock_has_no_hours_restriction(self):
        self.account.deposit(10)
        self.account.withdraw(10)
        self.assertEqual(self.balance(), Decimal("1000"))


if __name__ == "__main__":
    unittest.main()
