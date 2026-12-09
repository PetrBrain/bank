import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bank.bank import Bank
from account.bank_account import BankAccount
from account.investment import InvestmentAccount
from account.premium import PremiumAccount
from account.savings import SavingsAccount
from client.client import Client
from errors import AccountFrozenError, InsufficientFundsError, InvalidOperationError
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
        logins = [action for action in self.bank.actions if action.action == "authenticate_client"]
        self.assertEqual([action.suspicious for action in logins], [False, False, False, False, True, False])
        self.assertEqual(logins[4].client_id, self.client.id)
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

    def test_open_account_types_and_parameters(self):
        cases = (
            (BankAccount, {}, 2000),
            (SavingsAccount, {"monthly_interest_rate": Decimal("0.03"), "min_balance": 50}, 2000),
            (PremiumAccount, {"fee": 200, "overdraft": 300}, 1800),
            (InvestmentAccount, {}, 2000),
        )
        for account_type, options, expected_balance in cases:
            with self.subTest(account_type=account_type):
                account = self.bank.open_account(
                    self.client.id, Currency.RUB, 2000,
                    account_type=account_type, **options
                )
                self.assertIs(type(account), account_type)
                self.assertIs(account.owner, self.client)
                self.assertEqual(account.status, AccountStatus.ACTIVE)
                self.assertEqual(account.get_account_info()["balance"], Decimal(expected_balance))
                for name, value in options.items():
                    self.assertEqual(account.get_account_info()[name], Decimal(value))
                self.assertIs(self.bank.accounts[account.acc], account)
                self.assertIn(account.acc, self.client.account_numbers)
        self.assertEqual(self.bank.get_total_balance(Currency.RUB), Decimal("7800"))

    def test_investments_are_included_in_totals_and_prevent_closure(self):
        account = self.bank.open_account(self.client.id, Currency.RUB, 100, account_type=InvestmentAccount)
        self.bank.open_account(self.other.id, Currency.RUB, 90)
        self.bank.open_account(self.client.id, Currency.USD, 500, account_type=InvestmentAccount).invest("etf", 500)
        account.invest("stocks", 40)
        account.invest("bonds", 60)

        self.assertEqual(account.get_account_info()["balance"], Decimal("0"))
        self.assertEqual(self.bank.get_total_balance(Currency.RUB), Decimal("190"))
        self.assertEqual(self.bank.get_total_balance(Currency.USD), Decimal("500"))
        self.assertEqual(self.bank.get_clients_ranking(Currency.RUB)[0], (self.client, Decimal("100")))
        with self.assertRaises(InvalidOperationError):
            self.bank.close_account(account.acc)
        self.assertEqual(account.status, AccountStatus.ACTIVE)

        empty = self.bank.open_account(self.client.id, Currency.RUB, account_type=InvestmentAccount)
        self.bank.close_account(empty.acc)
        self.assertEqual(empty.status, AccountStatus.CLOSED)

    def test_open_account_failure_does_not_register_account(self):
        with self.assertRaises(InvalidOperationError):
            self.bank.open_account(self.client.id, Currency.RUB, account_type=str)
        with self.assertRaises(InvalidOperationError):
            self.bank.open_account(self.client.id, Currency.RUB, account_type=SavingsAccount,
                                   monthly_interest_rate=2, min_balance=0)
        with self.assertRaises(InsufficientFundsError):
            self.bank.open_account(self.client.id, Currency.RUB, account_type=PremiumAccount)
        with self.assertRaises(TypeError):
            self.bank.open_account(self.client.id, Currency.RUB, account_type=SavingsAccount)
        self.assertEqual(self.bank.accounts, {})
        self.assertEqual(self.client.account_numbers, [])

        account = self.bank.open_account(self.client.id, Currency.RUB, acc="same")
        with self.assertRaises(InvalidOperationError):
            self.bank.open_account(self.client.id, Currency.RUB, acc="same")
        self.assertEqual(self.bank.accounts, {account.acc: account})
        self.assertEqual(self.client.account_numbers, [account.acc])

    def test_night_boundaries(self):
        account = self.bank.open_account(self.client.id, Currency.RUB)
        for hour in (0, 4):
            self.now = datetime(2026, 1, 1, hour, 59)
            with self.assertRaises(InvalidOperationError):
                self.bank.freeze_account(account.acc)
            with self.assertRaises(InvalidOperationError):
                self.bank.authenticate_client(self.client.id, "secret")
        self.now = datetime(2026, 1, 1, 5)
        self.bank.freeze_account(account.acc)
        self.bank.unfreeze_account(account.acc)
        self.assertTrue(self.bank.authenticate_client(self.client.id, "secret"))

    def test_journal_and_night_restrictions_for_all_bank_methods(self):
        account = self.bank.open_account(self.client.id, Currency.RUB)
        calls = (
            ("add_client", lambda: self.bank.add_client(self.other, "secret")),
            ("open_account", lambda: self.bank.open_account(self.client.id, Currency.RUB)),
            ("close_account", lambda: self.bank.close_account(account.acc)),
            ("freeze_account", lambda: self.bank.freeze_account(account.acc)),
            ("unfreeze_account", lambda: self.bank.unfreeze_account(account.acc)),
            ("authenticate_client", lambda: self.bank.authenticate_client(self.client.id, "secret")),
            ("search_accounts", lambda: self.bank.search_accounts()),
            ("get_total_balance", lambda: self.bank.get_total_balance(Currency.RUB)),
            ("get_clients_ranking", lambda: self.bank.get_clients_ranking(Currency.RUB)),
        )
        for hour, minute in ((0, 0), (4, 59)):
            self.now = datetime(2026, 1, 1, hour, minute)
            for name, call in calls:
                with self.subTest(hour=hour, method=name):
                    with self.assertRaises(InvalidOperationError):
                        call()
                    entry = self.bank.actions[-1]
                    self.assertEqual(entry.action, name)
                    self.assertFalse(entry.success)
                    self.assertFalse(entry.suspicious)
        self.assertEqual(account.status, AccountStatus.ACTIVE)
        self.now = datetime(2026, 1, 1, 5)
        self.bank.search_accounts()
        entry = self.bank.actions[-1]
        self.assertTrue(entry.success)
        entry.set_suspicious(True)
        self.assertTrue(entry.suspicious)
        entry.set_suspicious(False)
        self.assertFalse(entry.suspicious)
        with self.assertRaises(ValueError):
            entry.set_suspicious("yes")
        self.now = datetime(2026, 1, 1, 23, 59)
        self.bank.get_total_balance(Currency.RUB)
        self.assertTrue(self.bank.actions[-1].success)

    def test_journal_records_failures_without_passwords(self):
        with self.assertRaises(InvalidOperationError):
            self.bank.open_account("unknown", Currency.RUB)
        entry = self.bank.actions[-1]
        self.assertEqual(entry.action, "open_account")
        self.assertFalse(entry.success)
        self.assertNotIn("secret", repr(vars(entry)))

    def test_bank_operations_do_not_add_account_attributes(self):
        account = self.bank.open_account(self.client.id, Currency.RUB, 100)
        self.assertNotIn("_operation_guard", vars(account))
        account.deposit(10)
        account.withdraw(10)
        self.assertEqual(account.get_account_info()["balance"], Decimal("100"))
        self.assertNotIn("_operation_guard", vars(account))

    def test_invalid_or_duplicate_client(self):
        with self.assertRaises(InvalidOperationError):
            self.bank.add_client(self.client, "secret")
        with self.assertRaises(InvalidOperationError):
            self.bank.open_account("unknown", Currency.RUB)
        with self.assertRaises(InvalidOperationError):
            self.bank.get_total_balance("RUB")

    def test_account_money_operations_follow_bank_hours(self):
        ordinary = self.bank.open_account(self.client.id, Currency.RUB, 1000)
        savings = self.bank.open_account(self.client.id, Currency.RUB, 1000, account_type=SavingsAccount,
                                         monthly_interest_rate=Decimal("0.01"), min_balance=0)
        premium = self.bank.open_account(self.client.id, Currency.RUB, 1000, account_type=PremiumAccount, fee=0)
        investment = self.bank.open_account(self.client.id, Currency.RUB, 1000, account_type=InvestmentAccount)
        operations = (
            ("deposit", lambda account: account.deposit(10)),
            ("withdraw", lambda account: account.withdraw(10)),
        )
        for hour, minute in ((0, 0), (4, 59)):
            self.now = datetime(2026, 1, 1, hour, minute)
            for account in (ordinary, savings, premium, investment):
                for name, operation in operations:
                    with self.subTest(hour=hour, account=type(account).__name__, operation=name):
                        with self.assertRaises(InvalidOperationError):
                            operation(account)
            with self.assertRaises(InvalidOperationError):
                savings.apply_monthly_interest()
            with self.assertRaises(InvalidOperationError):
                investment.invest("stocks", 10)
        for account in (ordinary, savings, premium, investment):
            self.assertEqual(account.get_account_info()["balance"], Decimal("1000"))
        self.now = datetime(2026, 1, 1, 5)
        ordinary.deposit(10)
        ordinary.withdraw(10)
        savings.apply_monthly_interest()
        investment.invest("stocks", 10)
        self.assertEqual(savings.get_account_info()["balance"], Decimal("1010.00"))


if __name__ == "__main__":
    unittest.main()