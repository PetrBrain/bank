import sys
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from account.investment import InvestmentAccount
from account.premium import PremiumAccount
from account.savings import SavingsAccount
from bank.bank import Bank
from client.client import Client
from demo.bank_demo import BankDemo
from errors import AccountFrozenError, InsufficientFundsError, InvalidOperationError
from models.currency import Currency
from models.transaction_type import TransactionType
from transaction.transaction import Transaction
from transaction.transaction_processor import TransactionProcessor


class BalanceHistoryTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, 12, 0)
        self.bank = Bank(clock=lambda: self.now)
        self.alice = Client("Alice", 25, "Smith", "", {})
        self.bob = Client("Bob", 30, "Brown", "", {})
        self.bank.add_client(self.alice, "secret1")
        self.bank.add_client(self.bob, "secret2")

    def advance(self, minutes=10):
        self.now += timedelta(minutes=minutes)

    def test_direct_operations_recorded_in_account_and_bank(self):
        acc = self.bank.open_account(self.alice.id, Currency.RUB, Decimal("1000.00"))
        self.advance()
        acc.deposit(Decimal("500.00"))
        self.advance()
        acc.withdraw(Decimal("300.00"))

        expected = [
            ("open", Decimal("1000.00"), Decimal("1000.00")),
            ("deposit", Decimal("500.00"), Decimal("1500.00")),
            ("withdraw", Decimal("-300.00"), Decimal("1200.00")),
        ]
        self.assertEqual(
            [(r.operation, r.delta, r.balance_after) for r in acc.balance_history],
            expected,
        )
        self.assertEqual(acc.balance_history, self.bank.balance_history)

    def test_subclass_operations_recorded(self):
        savings = self.bank.open_account(
            self.alice.id, Currency.RUB, Decimal("1000.00"),
            account_type=SavingsAccount, monthly_interest_rate=Decimal("0.05"), min_balance=Decimal("100.00"),
        )
        self.advance()
        savings.apply_monthly_interest()

        premium = self.bank.open_account(
            self.alice.id, Currency.RUB, Decimal("5000.00"),
            account_type=PremiumAccount, fee=Decimal("1000.00"),
        )
        self.advance()
        premium.withdraw(Decimal("1000.00"))

        invest = self.bank.open_account(
            self.alice.id, Currency.RUB, Decimal("2000.00"),
            account_type=InvestmentAccount,
        )
        self.advance()
        invest.invest("stocks", Decimal("600.00"))

        self.assertEqual(
            [(r.operation, r.delta, r.balance_after) for r in savings.balance_history],
            [("open", Decimal("1000.00"), Decimal("1000.00")),
             ("monthly_interest", Decimal("50.00"), Decimal("1050.00"))],
        )
        self.assertEqual(
            [(r.operation, r.delta, r.balance_after) for r in premium.balance_history],
            [("open", Decimal("5000.00"), Decimal("5000.00")),
             ("opening_fee", Decimal("-1000.00"), Decimal("4000.00")),
             ("withdraw", Decimal("-1000.00"), Decimal("3000.00"))],
        )
        self.assertEqual(
            [(r.operation, r.delta, r.balance_after) for r in invest.balance_history],
            [("open", Decimal("2000.00"), Decimal("2000.00")),
             ("invest", Decimal("-600.00"), Decimal("1400.00"))],
        )

    def test_failed_operations_and_duplicate_open_do_not_record(self):
        acc = self.bank.open_account(self.alice.id, Currency.RUB, Decimal("100.00"), acc="acc-1")
        with self.assertRaises(InvalidOperationError):
            self.bank.open_account(self.alice.id, Currency.RUB, Decimal("50.00"), acc="acc-1")
        with self.assertRaises(InsufficientFundsError):
            self.bank.open_account(
                self.alice.id, Currency.RUB, Decimal("100.00"),
                account_type=PremiumAccount, fee=Decimal("1000.00"),
            )
        with self.assertRaises(InvalidOperationError):
            acc.withdraw(Decimal("99.00"))
        self.bank.freeze_account(acc.acc)
        with self.assertRaises(AccountFrozenError):
            acc.deposit(Decimal("10.00"))

        self.assertEqual(len(acc.balance_history), 1)
        self.assertEqual(len(self.bank.balance_history), 1)

    def test_transactions_and_filtering_in_bank(self):
        alice_rub = self.bank.open_account(self.alice.id, Currency.RUB, Decimal("2000.00"))
        bob_rub = self.bank.open_account(self.bob.id, Currency.RUB, Decimal("500.00"))
        alice_usd = self.bank.open_account(self.alice.id, Currency.USD, Decimal("100.00"))
        processor = TransactionProcessor(self.bank.accounts, clock=lambda: self.now)

        self.advance()
        tx = Transaction("tx-1", TransactionType.INTERNAL, Decimal("400.00"),
                         Currency.RUB, alice_rub.acc, bob_rub.acc)
        processor.process(tx)

        alice_rub_history = self.bank.get_balance_history(client_id=self.alice.id, currency=Currency.RUB)
        self.assertEqual(
            [(r.operation, r.delta, r.balance_after) for r in alice_rub_history],
            [("open", Decimal("2000.00"), Decimal("2000.00")),
             ("withdraw", Decimal("-400.00"), Decimal("1600.00"))],
        )
        bob_history = self.bank.get_balance_history(account_number=bob_rub.acc)
        self.assertEqual(
            [(r.operation, r.delta, r.balance_after) for r in bob_history],
            [("open", Decimal("500.00"), Decimal("500.00")),
             ("deposit", Decimal("400.00"), Decimal("900.00"))],
        )
        usd_history = self.bank.get_balance_history(currency=Currency.USD)
        self.assertEqual([r.account_number for r in usd_history], [alice_usd.acc])
        self.assertIn("balance_after", usd_history[0].to_dict())

    def test_bank_demo_balance_history_matches_final_balances(self):
        demo = BankDemo()
        demo.fill()
        self.assertGreater(len(demo.bank.balance_history), len(demo.bank.accounts))
        for account in demo.bank.accounts.values():
            history = demo.bank.get_balance_history(account_number=account.acc)
            self.assertGreaterEqual(len(history), 1)
            self.assertEqual(history[-1].balance_after, account.get_account_info()["balance"])
            self.assertEqual(sum(r.delta for r in history), account.get_account_info()["balance"])


if __name__ == "__main__":
    unittest.main()
