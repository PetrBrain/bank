import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from account.bank_account import BankAccount
from audit.audit_log import AuditLog
from audit.audit_report import AuditReport
from audit.risk_analyzer import RiskAnalyzer
from bank.bank import Bank
from client.client import Client
from errors import InvalidOperationError
from models.currency import Currency
from models.risk_factor import RiskFactor
from models.risk_level import RiskLevel
from models.transaction_status import TransactionStatus
from models.transaction_type import TransactionType
from transaction.transaction import Transaction
from transaction.transaction_processor import TransactionProcessor


class AuditReportTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, 12)
        clock = lambda: self.now
        self.log = AuditLog(clock=clock)
        self.bank = Bank(clock=clock, audit_log=self.log)
        self.client = Client("Petr", 25, "Man", "", {})
        self.other = Client("Anna", 30, "Smith", "", {})
        self.bank.add_client(self.client, "secret")
        self.bank.add_client(self.other, "other")
        self.sender = self.bank.open_account(self.client.id, Currency.RUB, 100000)
        self.receiver = self.bank.open_account(self.other.id, Currency.RUB)
        self.new_receiver = self.bank.open_account(self.other.id, Currency.RUB)
        self.processor = TransactionProcessor(
            self.bank.accounts, audit_log=self.log,
            risk_analyzer=RiskAnalyzer(clock=clock, large_amount_limits={Currency.RUB: Decimal("1000")}),
        )
        self.report = AuditReport(self.log)

    def transfer(self, number, amount, receiver, sender=None):
        sender = sender or self.sender
        return self.processor.process(Transaction(number, TransactionType.INTERNAL, Decimal(amount),
                                                  Currency.RUB, Decimal("0"), sender.acc, receiver.acc))

    def run_mixed_transactions(self):
        statuses = [
            self.transfer("ordinary-1", 100, self.receiver),
            self.transfer("ordinary-2", 200, self.receiver),
            self.transfer("large-known", 5000, self.receiver),
            self.transfer("large-new", 5000, self.new_receiver),
        ]
        self.now = datetime(2026, 1, 2, 2)
        statuses.append(self.transfer("night", 100, self.receiver))
        self.now = datetime(2026, 1, 2, 12)
        self.bank.freeze_account(self.sender.acc)
        statuses.append(self.transfer("frozen", 100, self.receiver))
        self.bank.unfreeze_account(self.sender.acc)
        return [transaction.status for transaction in statuses]

    def test_mixed_transactions(self):
        self.assertEqual(self.run_mixed_transactions(), [
            TransactionStatus.COMPLETED, TransactionStatus.COMPLETED, TransactionStatus.COMPLETED,
            TransactionStatus.REJECTED, TransactionStatus.COMPLETED, TransactionStatus.REJECTED,
        ])

    def test_suspicious_operations(self):
        self.run_mixed_transactions()
        for _ in range(3):
            self.bank.authenticate_client(self.other.id, "bad")
        suspicious = self.report.suspicious_operations()
        self.assertEqual([entry.transaction_id for entry in suspicious],
                         ["ordinary-1", "large-known", "large-new", "night"])
        self.assertEqual(suspicious[2].details["risk_level"], RiskLevel.HIGH)

    def test_suspicious_actions(self):
        self.run_mixed_transactions()
        self.assertEqual(self.report.suspicious_actions(), [])
        for _ in range(3):
            self.bank.authenticate_client(self.other.id, "bad")
        actions = self.report.suspicious_actions()
        self.assertEqual([(entry.event, entry.client_id) for entry in actions],
                         [("authenticate_client", self.other.id)])

    def test_client_risk_profile(self):
        self.run_mixed_transactions()
        profile = self.report.client_risk_profile(self.client.id)
        self.assertEqual(profile["operations"], 6)
        self.assertEqual(profile["risk_levels"], {RiskLevel.LOW: 2, RiskLevel.MEDIUM: 3, RiskLevel.HIGH: 1})
        self.assertEqual(profile["blocked"], 1)
        self.assertEqual(profile["factors"], {RiskFactor.LARGE_AMOUNT: 2, RiskFactor.NEW_RECEIVER: 2,
                                              RiskFactor.NIGHT_OPERATION: 1})
        self.assertEqual(profile["risk_level"], RiskLevel.HIGH)
        self.assertEqual(profile["suspicious_actions"], 0)

    def test_profile_of_client_without_operations(self):
        for _ in range(3):
            self.bank.authenticate_client(self.other.id, "bad")
        profile = self.report.client_risk_profile(self.other.id)
        self.assertEqual(profile["operations"], 0)
        self.assertEqual(profile["blocked"], 0)
        self.assertEqual(profile["factors"], {})
        self.assertEqual(profile["risk_level"], RiskLevel.LOW)
        self.assertEqual(profile["suspicious_actions"], 1)

    def test_error_statistics(self):
        self.run_mixed_transactions()
        with self.assertRaises(InvalidOperationError):
            self.bank.freeze_account("missing")
        statistics = self.report.error_statistics()
        self.assertEqual(statistics["total"], 3)
        self.assertEqual(statistics["by_type"], {"SuspiciousOperationError": 1, "AccountFrozenError": 1,
                                                 "InvalidOperationError": 1})
        self.assertEqual(statistics["by_event"], {"transaction_rejected": 2, "freeze_account": 1})

    def test_report_requires_audit_log(self):
        with self.assertRaises(ValueError):
            AuditReport([])


if __name__ == "__main__":
    unittest.main()
