from datetime import datetime, timedelta
from decimal import Decimal

from audit.risk_assessment import RiskAssessment
from errors import InvalidOperationError
from models.currency import Currency
from models.risk_factor import RiskFactor
from models.risk_level import RiskLevel
from utils import _to_money

DEFAULT_LARGE_AMOUNT_LIMITS = {
    Currency.RUB: Decimal("100000"),
    Currency.USD: Decimal("1000"),
    Currency.EUR: Decimal("1000"),
    Currency.KZT: Decimal("500000"),
    Currency.CNY: Decimal("10000"),
}

DEFAULT_WEIGHTS = {
    RiskFactor.LARGE_AMOUNT: 2,
    RiskFactor.FREQUENT_OPERATIONS: 1,
    RiskFactor.NEW_RECEIVER: 1,
    RiskFactor.NIGHT_OPERATION: 1,
}

NIGHT_END_HOUR = 5


class RiskAnalyzer:
    """Scores a transaction by risk factors: the sum of factor weights defines the risk level."""

    def __init__(
            self,
            clock=None,
            large_amount_limits=None,
            max_operations=5,
            frequency_window=timedelta(minutes=10),
            weights=None,
            high_risk_score=3,
    ):
        if not isinstance(max_operations, int) or isinstance(max_operations, bool) or max_operations < 1:
            raise InvalidOperationError("max_operations must be a positive integer")
        if not isinstance(frequency_window, timedelta) or frequency_window <= timedelta(0):
            raise InvalidOperationError("frequency_window must be a positive timedelta")
        if not isinstance(high_risk_score, int) or isinstance(high_risk_score, bool) or high_risk_score < 2:
            raise InvalidOperationError("high_risk_score must be an integer of at least 2")
        limits = DEFAULT_LARGE_AMOUNT_LIMITS if large_amount_limits is None else large_amount_limits
        self._large_amount_limits = {}
        for currency, limit in limits.items():
            if not isinstance(currency, Currency):
                raise InvalidOperationError("limit currency must be an instance of Currency")
            limit = _to_money(limit, "large amount limit must be a finite number")
            if limit <= 0:
                raise InvalidOperationError("large amount limit must be positive")
            self._large_amount_limits[currency] = limit
        self._weights = dict(DEFAULT_WEIGHTS)
        for factor, weight in (weights or {}).items():
            if not isinstance(factor, RiskFactor):
                raise InvalidOperationError("weight key must be an instance of RiskFactor")
            if not isinstance(weight, int) or isinstance(weight, bool) or weight < 0:
                raise InvalidOperationError("weight must be a non-negative integer")
            self._weights[factor] = weight
        self._clock = clock or datetime.now
        self._max_operations = max_operations
        self._frequency_window = frequency_window
        self._high_risk_score = high_risk_score
        self._attempts = {}
        self._known_receivers = {}

    def analyze(self, transaction):
        """Assesses the transaction and records the attempt for the frequency check."""
        now = self._clock()
        amount = _to_money(transaction.summ, "invalid amount")
        factors = []
        limit = self._large_amount_limits.get(transaction.currency)
        if limit is not None and amount >= limit:
            factors.append(RiskFactor.LARGE_AMOUNT)
        if self._recent_attempts(transaction.sender_acc, now) >= self._max_operations:
            factors.append(RiskFactor.FREQUENT_OPERATIONS)
        if transaction.receiver_acc not in self._known_receivers.get(transaction.sender_acc, set()):
            factors.append(RiskFactor.NEW_RECEIVER)
        if now.hour < NIGHT_END_HOUR:
            factors.append(RiskFactor.NIGHT_OPERATION)
        self._attempts.setdefault(transaction.sender_acc, []).append(now)
        score = sum(self._weights[factor] for factor in factors)
        return RiskAssessment(self._level(score), score, tuple(factors))

    def register_completed(self, transaction):
        """Remembers the receiver as known after a successful transfer."""
        self._known_receivers.setdefault(transaction.sender_acc, set()).add(transaction.receiver_acc)

    def _recent_attempts(self, account_number, now):
        start = now - self._frequency_window
        attempts = [moment for moment in self._attempts.get(account_number, []) if moment > start]
        self._attempts[account_number] = attempts
        return len(attempts)

    def _level(self, score):
        if score >= self._high_risk_score:
            return RiskLevel.HIGH
        if score > 0:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW
