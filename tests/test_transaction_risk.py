import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from account.bank_account import BankAccount
from audit.audit_events import (
    RISK_ASSESSMENT,
    TRANSACTION_ATTEMPT_FAILED,
    TRANSACTION_COMPLETED,
    TRANSACTION_REJECTED,
)
from audit.audit_log import AuditLog
from audit.risk_analyzer import RiskAnalyzer
from client.client import Client
from errors import AccountFrozenError
from models.account_status import AccountStatus
from models.audit_level import AuditLevel
from models.currency import Currency
from models.risk_factor import RiskFactor
from models.risk_level import RiskLevel
from models.transaction_status import TransactionStatus
from models.transaction_type import TransactionType
from transaction.transaction import Transaction
from transaction.transaction_processor import TransactionProcessor


class TransactionRiskTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, 12)
        self.client = Client("Petr", 25, "Man", "", {})
        self.sender = BankAccount(self.client, 100000, AccountStatus.ACTIVE, Currency.RUB)
        self.receiver = BankAccount(Client("Anna", 30, "Smith", "", {}), 0, AccountStatus.ACTIVE, Currency.RUB)
        self.accounts = {self.sender.acc: self.sender, self.receiver.acc: self.receiver}
        self.analyzer = RiskAnalyzer(clock=lambda: self.now, large_amount_limits={Currency.RUB: Decimal("1000")})
        self.log = AuditLog(clock=lambda: self.now)
        self.processor = TransactionProcessor(self.accounts, max_retries=1, clock=lambda: self.now,
                                              risk_analyzer=self.analyzer, audit_log=self.log)

    def transaction(self, amount=100, number="1"):
        return Transaction(number, TransactionType.INTERNAL, Decimal(amount), Currency.RUB,
                           self.sender.acc, self.receiver.acc)

    def balances(self):
        return (self.sender.get_account_info()["balance"], self.receiver.get_account_info()["balance"])

    def test_high_risk_transfer_is_blocked(self):
        transaction = self.processor.process(self.transaction(5000))
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertIn("blocked by risk analysis", transaction.rejected_reason)
        self.assertIsNotNone(transaction.finished_at)
        self.assertEqual(self.balances(), (Decimal("100000"), Decimal("0")))
        assessment, rejection = self.log.entries
        self.assertEqual((assessment.event, assessment.level), (RISK_ASSESSMENT, AuditLevel.CRITICAL))
        self.assertEqual(assessment.details["risk_level"], RiskLevel.HIGH)
        self.assertTrue(assessment.details["blocked"])
        self.assertTrue(assessment.details["suspicious"])
        self.assertEqual(assessment.client_id, self.client.id)
        self.assertEqual(assessment.account_number, self.sender.acc)
        self.assertEqual(assessment.transaction_id, "1")
        self.assertEqual((rejection.event, rejection.level), (TRANSACTION_REJECTED, AuditLevel.ERROR))
        self.assertEqual(rejection.details["error_type"], "SuspiciousOperationError")
        self.assertEqual(len(self.processor.errors), 1)

    def test_blocked_transfer_does_not_make_receiver_known(self):
        self.processor.process(self.transaction(5000))
        assessment = self.analyzer.analyze(self.transaction())
        self.assertIn(RiskFactor.NEW_RECEIVER, assessment.factors)

    def test_medium_risk_transfer_is_executed_and_logged(self):
        transaction = self.processor.process(self.transaction())
        self.assertEqual(transaction.status, TransactionStatus.COMPLETED)
        self.assertEqual(self.balances(), (Decimal("99900"), Decimal("100")))
        assessment, completion = self.log.entries
        self.assertEqual(assessment.level, AuditLevel.WARNING)
        self.assertEqual(assessment.details["factors"], (RiskFactor.NEW_RECEIVER,))
        self.assertFalse(assessment.details["blocked"])
        self.assertEqual((completion.event, completion.level), (TRANSACTION_COMPLETED, AuditLevel.INFO))

    def test_completed_transfer_makes_receiver_known(self):
        self.processor.process(self.transaction(number="1"))
        self.processor.process(self.transaction(5000, number="2"))
        self.assertEqual(self.balances(), (Decimal("94900"), Decimal("5100")))
        last_assessment = self.log.filter(event=RISK_ASSESSMENT)[-1]
        self.assertEqual(last_assessment.details["risk_level"], RiskLevel.MEDIUM)
        self.assertEqual(last_assessment.details["factors"], (RiskFactor.LARGE_AMOUNT,))

    def test_night_transfer_is_flagged_and_rejected(self):
        self.analyzer.register_completed(self.transaction())
        self.now = datetime(2026, 1, 1, 3)
        transaction = self.processor.process(self.transaction())
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertIn("00:00 to 05:00", transaction.rejected_reason)
        self.assertEqual(self.balances(), (Decimal("100000"), Decimal("0")))
        assessment, rejection = self.log.entries
        self.assertEqual(assessment.details["factors"], (RiskFactor.NIGHT_OPERATION,))
        self.assertTrue(assessment.details["suspicious"])
        self.assertFalse(assessment.details["blocked"])
        self.assertEqual(rejection.details["error_type"], "InvalidOperationError")

    def test_risk_is_assessed_once_for_retries(self):
        withdraw = self.sender.withdraw
        with patch.object(self.sender, "withdraw") as attempt:
            def withdraw_on_retry(amount):
                if attempt.call_count == 1:
                    raise AccountFrozenError("temporary")
                return withdraw(amount)
            attempt.side_effect = withdraw_on_retry
            transaction = self.processor.process(self.transaction())
        self.assertEqual(transaction.status, TransactionStatus.COMPLETED)
        self.assertEqual([entry.event for entry in self.log.entries],
                         [RISK_ASSESSMENT, TRANSACTION_ATTEMPT_FAILED, TRANSACTION_COMPLETED])
        self.assertEqual(self.log.entries[1].level, AuditLevel.WARNING)

    def test_exhausted_retries_are_logged_as_rejection(self):
        self.sender.status = AccountStatus.FROZEN
        transaction = self.processor.process(self.transaction())
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertEqual([entry.event for entry in self.log.entries],
                         [RISK_ASSESSMENT, TRANSACTION_ATTEMPT_FAILED, TRANSACTION_REJECTED])
        self.assertEqual(self.log.entries[-1].details["error_type"], "AccountFrozenError")
        self.assertEqual(len(self.processor.errors), 2)

    def test_invalid_amount_is_rejected_not_raised(self):
        transaction = self.processor.process(self.transaction("NaN"))
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertEqual(self.log.entries[-1].details["error_type"], "InvalidOperationError")

    def test_unknown_sender_is_logged_without_client(self):
        transaction = self.transaction()
        transaction.sender_acc = "missing"
        self.processor.process(transaction)
        self.assertEqual(transaction.status, TransactionStatus.REJECTED)
        self.assertIsNone(self.log.entries[-1].client_id)
        self.assertEqual(self.log.entries[-1].account_number, "missing")


if __name__ == "__main__":
    unittest.main()
