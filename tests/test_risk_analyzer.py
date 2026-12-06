import sys
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from audit.risk_analyzer import RiskAnalyzer
from errors import InvalidOperationError
from models.currency import Currency
from models.risk_factor import RiskFactor
from models.risk_level import RiskLevel
from models.transaction_type import TransactionType
from transaction.transaction import Transaction


class RiskAnalyzerTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, 12)
        self.analyzer = RiskAnalyzer(clock=lambda: self.now,
                                     large_amount_limits={Currency.RUB: Decimal("1000")})

    def transaction(self, amount=100, receiver="receiver", sender="sender"):
        return Transaction("1", TransactionType.INTERNAL, Decimal(amount), Currency.RUB,
                           Decimal("0"), sender, receiver)

    def known_receiver(self, receiver="receiver"):
        self.analyzer.register_completed(self.transaction(receiver=receiver))

    def test_ordinary_transfer_to_known_receiver_is_low_risk(self):
        self.known_receiver()
        assessment = self.analyzer.analyze(self.transaction())
        self.assertEqual(assessment.level, RiskLevel.LOW)
        self.assertEqual(assessment.score, 0)
        self.assertEqual(assessment.factors, ())

    def test_new_receiver_is_medium_risk(self):
        assessment = self.analyzer.analyze(self.transaction())
        self.assertEqual(assessment.level, RiskLevel.MEDIUM)
        self.assertEqual(assessment.factors, (RiskFactor.NEW_RECEIVER,))
        self.known_receiver("other")
        self.assertIn(RiskFactor.NEW_RECEIVER, self.analyzer.analyze(self.transaction()).factors)

    def test_large_amount_boundary(self):
        self.known_receiver()
        self.assertEqual(self.analyzer.analyze(self.transaction(999)).factors, ())
        assessment = self.analyzer.analyze(self.transaction(1000))
        self.assertEqual(assessment.factors, (RiskFactor.LARGE_AMOUNT,))
        self.assertEqual(assessment.level, RiskLevel.MEDIUM)

    def test_currency_without_limit_is_not_large(self):
        self.known_receiver()
        transaction = self.transaction(10 ** 9)
        transaction.currency = Currency.USD
        self.assertEqual(self.analyzer.analyze(transaction).factors, ())

    def test_large_amount_to_new_receiver_is_high_risk(self):
        assessment = self.analyzer.analyze(self.transaction(5000))
        self.assertEqual(assessment.level, RiskLevel.HIGH)
        self.assertEqual(assessment.score, 3)
        self.assertEqual(set(assessment.factors), {RiskFactor.LARGE_AMOUNT, RiskFactor.NEW_RECEIVER})

    def test_frequent_operations_within_window(self):
        self.known_receiver()
        for _ in range(5):
            self.assertEqual(self.analyzer.analyze(self.transaction()).factors, ())
            self.now += timedelta(minutes=1)
        self.assertEqual(self.analyzer.analyze(self.transaction()).factors, (RiskFactor.FREQUENT_OPERATIONS,))
        self.assertEqual(self.analyzer.analyze(self.transaction(sender="another")).factors,
                         (RiskFactor.NEW_RECEIVER,))
        self.now += timedelta(minutes=10)
        self.assertEqual(self.analyzer.analyze(self.transaction()).factors, ())

    def test_night_boundaries(self):
        self.known_receiver()
        for hour, minute, expected in ((0, 0, True), (4, 59, True), (5, 0, False), (23, 59, False)):
            with self.subTest(hour=hour, minute=minute):
                self.now = datetime(2026, 1, 2, hour, minute)
                factors = self.analyzer.analyze(self.transaction()).factors
                self.assertEqual(RiskFactor.NIGHT_OPERATION in factors, expected)

    def test_night_transfer_to_new_receiver_with_frequency_is_high_risk(self):
        self.now = datetime(2026, 1, 2, 3)
        analyzer = RiskAnalyzer(clock=lambda: self.now, max_operations=1)
        analyzer.analyze(self.transaction())
        assessment = analyzer.analyze(self.transaction())
        self.assertEqual(assessment.level, RiskLevel.HIGH)
        self.assertEqual(set(assessment.factors), {RiskFactor.NIGHT_OPERATION, RiskFactor.NEW_RECEIVER,
                                                   RiskFactor.FREQUENT_OPERATIONS})

    def test_custom_weights_and_threshold(self):
        analyzer = RiskAnalyzer(clock=lambda: self.now, weights={RiskFactor.NEW_RECEIVER: 0}, high_risk_score=2)
        self.assertEqual(analyzer.analyze(self.transaction()).level, RiskLevel.LOW)
        self.assertEqual(analyzer.analyze(self.transaction(10 ** 6)).level, RiskLevel.HIGH)

    def test_invalid_amount(self):
        with self.assertRaises(InvalidOperationError):
            self.analyzer.analyze(self.transaction("NaN"))

    def test_invalid_configuration(self):
        options = (
            {"max_operations": 0}, {"max_operations": True}, {"frequency_window": timedelta(0)},
            {"frequency_window": 10}, {"high_risk_score": 1}, {"large_amount_limits": {"RUB": 10}},
            {"large_amount_limits": {Currency.RUB: 0}}, {"weights": {"night": 1}},
            {"weights": {RiskFactor.NIGHT_OPERATION: -1}},
        )
        for option in options:
            with self.subTest(option=option), self.assertRaises(InvalidOperationError):
                RiskAnalyzer(**option)


if __name__ == "__main__":
    unittest.main()
