import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from account.bank_account import BankAccount
from account.premium import PremiumAccount
from client.client import Client
from errors import AccountFrozenError, InsufficientFundsError, InvalidOperationError
from models.account_status import AccountStatus
from models.currency import Currency
from models.transaction_status import TransactionStatus
from models.transaction_type import TransactionType
from transaction.transaction import Transaction
from transaction.transaction_processor import TransactionProcessor


class TransactionProcessorTest(unittest.TestCase):
    def setUp(self):
        client = Client("Petr", 25, "Man", "", {})
        self.sender = BankAccount(client, 1000, AccountStatus.ACTIVE, Currency.RUB)
        self.receiver = BankAccount(client, 0, AccountStatus.ACTIVE, Currency.USD)
        self.accounts = {self.sender.acc: self.sender, self.receiver.acc: self.receiver}
        self.processor = TransactionProcessor(
            self.accounts, {(Currency.RUB, Currency.USD): Decimal("0.01")},
        )

    def transaction(self, amount=100):
        return Transaction("1", TransactionType.INTERNAL, Decimal(amount), Currency.RUB,
                           Decimal("2"), self.sender.acc, self.receiver.acc)

    def test_internal_conversion_and_fee(self):
        transaction = self.processor.process(self.transaction())
        self.assertEqual(transaction.status, TransactionStatus.COMPLETED)
        self.assertEqual(transaction.fee, Decimal("2"))
        self.assertIsNotNone(transaction.finished_at)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("898"))
        self.assertEqual(self.receiver.get_account_info()["balance"], Decimal("1"))

    def test_frozen_recipient_does_not_lose_money(self):
        self.receiver.status = AccountStatus.FROZEN
        transaction = self.processor.process(self.transaction())
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertTrue(transaction.rejected_reason)
        self.assertIsNotNone(transaction.finished_at)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("1000"))
        self.assertEqual(self.receiver.get_account_info()["balance"], Decimal("0"))
        self.sender.d_limit = Decimal("10")
        transaction = self.processor.process(self.transaction())
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertIn("refund failed", transaction.rejected_reason)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("898"))

    def test_night_transfer_allowed(self):
        with patch("transaction.transaction_processor.datetime", create=True) as clock:
            clock.now.return_value = datetime(2026, 1, 1, 4, 59)
            processor = TransactionProcessor(self.accounts, {(Currency.RUB, Currency.USD): Decimal("0.01")})
            self.assertEqual(processor.process(self.transaction()).status, TransactionStatus.COMPLETED)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("898"))
        self.assertEqual(self.receiver.get_account_info()["balance"], Decimal("1"))

    def test_missing_rate_rejected(self):
        self.processor.exchange_rates.clear()
        self.assertEqual(self.processor.process(self.transaction()).status, TransactionStatus.REJECTED)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("1000"))

    def test_external_transfer_uses_transaction_fee(self):
        transaction = self.transaction()
        transaction.type = TransactionType.EXTERNAL
        transaction.receiver_acc = "external"
        self.processor.process(transaction)
        self.assertEqual(transaction.status, TransactionStatus.COMPLETED)
        self.assertEqual(transaction.fee, Decimal("2"))
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("898"))
        self.assertEqual(self.receiver.get_account_info()["balance"], Decimal("0"))

    def test_frozen_sender_and_invalid_amount(self):
        self.sender.status = AccountStatus.FROZEN
        self.assertEqual(self.processor.process(self.transaction()).status, TransactionStatus.REJECTED)
        self.sender.status = AccountStatus.ACTIVE
        self.assertEqual(self.processor.process(self.transaction(0)).status, TransactionStatus.REJECTED)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("1000"))

    def test_premium_overdraft(self):
        client = self.sender.owner
        premium = PremiumAccount(client, 100, AccountStatus.ACTIVE, Currency.RUB, fee=0, overdraft=1000)
        self.accounts[premium.acc] = premium
        transaction = self.transaction(200)
        transaction.sender_acc = premium.acc
        self.assertEqual(self.processor.process(transaction).status, TransactionStatus.COMPLETED)
        self.assertEqual(premium.get_account_info()["balance"], Decimal("-102"))

    def test_external_receiver_must_not_belong_to_bank(self):
        transaction = self.transaction()
        transaction.type = TransactionType.EXTERNAL
        self.processor.process(transaction)
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("1000"))

    def test_automatic_retry_after_transient_withdraw_failure(self):
        processor = TransactionProcessor(self.accounts, {(Currency.RUB, Currency.USD): Decimal("0.01")}, max_retries=1)
        transaction = self.transaction()
        withdraw = self.sender.withdraw
        with patch.object(self.sender, "withdraw") as attempt:
            def withdraw_on_retry(amount):
                if attempt.call_count == 1:
                    raise AccountFrozenError("temporary")
                return withdraw(amount)
            attempt.side_effect = withdraw_on_retry
            processor.process(transaction)
        self.assertEqual(attempt.call_count, 2)
        self.assertEqual(transaction.status, TransactionStatus.COMPLETED)
        self.assertEqual(transaction.failed_attempts, 1)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("898"))
        self.assertEqual(self.receiver.get_account_info()["balance"], Decimal("1"))

    def test_retry_after_sender_unfrozen(self):
        processor = TransactionProcessor(self.accounts, {(Currency.RUB, Currency.USD): Decimal("0.01")}, max_retries=1)
        transaction = self.transaction()
        self.sender.status = AccountStatus.FROZEN
        withdraw = self.sender.withdraw

        def unfreeze_after_failure(amount):
            try:
                return withdraw(amount)
            except AccountFrozenError:
                self.sender.status = AccountStatus.ACTIVE
                raise

        with patch.object(self.sender, "withdraw", side_effect=unfreeze_after_failure):
            processor.process(transaction)
        self.assertEqual(len(processor.errors), 1)
        self.assertEqual(transaction.status, TransactionStatus.COMPLETED)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("898"))
        self.assertEqual(self.receiver.get_account_info()["balance"], Decimal("1"))

    def test_retry_exhausted(self):
        processor = TransactionProcessor(self.accounts, max_retries=1)
        transaction = self.transaction()
        self.sender.status = AccountStatus.FROZEN
        self.receiver.currency = Currency.RUB
        processor.process(transaction)
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertEqual(len(processor.errors), 2)
        self.assertEqual(transaction.failed_attempts, 2)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("1000"))

    def test_retry_after_recipient_unfrozen(self):
        processor = TransactionProcessor(self.accounts, {(Currency.RUB, Currency.USD): Decimal("0.01")}, max_retries=1)
        transaction = self.transaction()
        self.receiver.status = AccountStatus.FROZEN
        deposit = self.receiver.deposit

        def unfreeze_after_failure(amount):
            try:
                return deposit(amount)
            except AccountFrozenError:
                self.receiver.status = AccountStatus.ACTIVE
                raise

        with patch.object(self.receiver, "deposit", side_effect=unfreeze_after_failure):
            processor.process(transaction)
        self.assertEqual(transaction.status, TransactionStatus.COMPLETED)
        self.assertEqual(transaction.failed_attempts, 1)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("898"))
        self.assertEqual(self.receiver.get_account_info()["balance"], Decimal("1"))

    def test_failed_refund_is_not_retried(self):
        processor = TransactionProcessor(self.accounts, {(Currency.RUB, Currency.USD): Decimal("0.01")}, max_retries=1)
        self.receiver.status = AccountStatus.FROZEN
        self.sender.d_limit = Decimal("10")
        with patch.object(self.sender, "withdraw", wraps=self.sender.withdraw) as withdraw:
            transaction = processor.process(self.transaction())
        self.assertEqual(withdraw.call_count, 1)
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertIn("refund failed", transaction.rejected_reason)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("898"))

    def test_retry_after_adding_funds(self):
        processor = TransactionProcessor(self.accounts, {(Currency.RUB, Currency.USD): Decimal("0.01")}, max_retries=1)
        self.sender.wd_limit = Decimal("2")
        transaction = self.transaction(1000)
        withdraw = self.sender.withdraw

        def fund_after_failure(amount):
            try:
                return withdraw(amount)
            except InsufficientFundsError:
                self.sender.deposit(100)
                raise

        with patch.object(self.sender, "withdraw", side_effect=fund_after_failure):
            processor.process(transaction)
        self.assertEqual(transaction.status, TransactionStatus.COMPLETED)
        self.assertEqual(transaction.failed_attempts, 1)
        self.assertEqual(self.sender.get_account_info()["balance"], Decimal("98"))

    def test_invalid_retry_count(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(InvalidOperationError):
                TransactionProcessor(self.accounts, max_retries=value)


if __name__ == "__main__":
    unittest.main()