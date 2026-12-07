from datetime import datetime
from decimal import Decimal

from account.bank_account import BankAccount
from audit.audit_events import (
    RISK_ASSESSMENT,
    TRANSACTION_ATTEMPT_FAILED,
    TRANSACTION_COMPLETED,
    TRANSACTION_REJECTED,
)
from errors import (
    AccountClosedError,
    AccountFrozenError,
    InsufficientFundsError,
    InvalidOperationError,
    SuspiciousOperationError,
)
from models.audit_level import AuditLevel
from models.risk_level import RiskLevel
from models.transaction_status import TransactionStatus
from models.transaction_type import TransactionType
from operating_hours import check_operating_hours
from utils import _to_money

RISK_AUDIT_LEVELS = {
    RiskLevel.LOW: AuditLevel.INFO,
    RiskLevel.MEDIUM: AuditLevel.WARNING,
    RiskLevel.HIGH: AuditLevel.CRITICAL,
}


class TransactionProcessor:
    def __init__(
            self,
            accounts,
            exchange_rates=None,
            max_retries=0,
            risk_analyzer=None,
            audit_log=None,
            external_fee_rate=Decimal("0.01"),
            clock=None,
    ):
        if not isinstance(max_retries, int) or isinstance(max_retries, bool) or max_retries < 0:
            raise InvalidOperationError("invalid retry count")
        external_fee_rate = _to_money(external_fee_rate, "invalid external fee rate")
        if external_fee_rate < 0 or external_fee_rate >= 1:
            raise InvalidOperationError("external fee rate must be between 0 and 1")
        self.external_fee_rate = external_fee_rate
        self._clock = clock or datetime.now
        self.accounts = accounts
        self.exchange_rates = dict(exchange_rates or {})
        self.max_retries = max_retries
        self.risk_analyzer = risk_analyzer
        self.audit_log = audit_log
        self.errors = []

    def process(self, transaction):
        if transaction.status != TransactionStatus.PENDING:
            raise InvalidOperationError("transaction is not pending")
        try:
            self._check_risk(transaction)
            check_operating_hours(self._clock())
            self._execute_with_retries(transaction)
        except (InvalidOperationError, AccountClosedError, AccountFrozenError,
                InsufficientFundsError, SuspiciousOperationError) as error:
            self.errors.append((transaction.ID, str(error)))
            transaction.rejected_reason = str(error)
            transaction.status = TransactionStatus.REJECTED
            self._audit(AuditLevel.ERROR, TRANSACTION_REJECTED, transaction, str(error),
                        error_type=type(error).__name__, failed_attempts=transaction.failed_attempts)
        else:
            transaction.status = TransactionStatus.COMPLETED
            if self.risk_analyzer is not None:
                self.risk_analyzer.register_completed(transaction)
            self._audit(AuditLevel.INFO, TRANSACTION_COMPLETED, transaction, "transaction completed",
                        failed_attempts=transaction.failed_attempts)
        transaction.finished_at = self._clock()
        return transaction

    def _check_risk(self, transaction):
        if self.risk_analyzer is None:
            return
        assessment = self.risk_analyzer.analyze(transaction)
        blocked = assessment.level == RiskLevel.HIGH
        self._audit(RISK_AUDIT_LEVELS[assessment.level], RISK_ASSESSMENT, transaction,
                    f"risk level: {assessment.level.value}",
                    risk_level=assessment.level, score=assessment.score, factors=assessment.factors,
                    suspicious=assessment.level != RiskLevel.LOW, blocked=blocked,
                    amount=transaction.summ, currency=transaction.currency,
                    receiver_acc=transaction.receiver_acc)
        if blocked:
            factors = ", ".join(factor.value for factor in assessment.factors)
            raise SuspiciousOperationError(f"operation blocked by risk analysis: {factors}")

    def _execute_with_retries(self, transaction):
        while True:
            try:
                self._execute(transaction)
                return
            except (InsufficientFundsError, AccountFrozenError) as error:
                transaction.failed_attempts += 1
                if transaction.failed_attempts > self.max_retries:
                    raise
                self.errors.append((transaction.ID, str(error)))
                self._audit(AuditLevel.WARNING, TRANSACTION_ATTEMPT_FAILED, transaction, str(error),
                            error_type=type(error).__name__, attempt=transaction.failed_attempts)

    def _audit(self, level, event, transaction, message, **details):
        if self.audit_log is None:
            return
        sender = self.accounts.get(transaction.sender_acc)
        client_id = sender.owner.id if isinstance(sender, BankAccount) else None
        self.audit_log.log(level, event, message, client_id=client_id,
                           account_number=transaction.sender_acc,
                           transaction_id=transaction.ID, details=details)

    def _fee(self, transaction, amount):
        if transaction.type == TransactionType.EXTERNAL:
            return (amount * self.external_fee_rate).quantize(Decimal("0.01"))
        return Decimal("0")

    def _execute(self, transaction):
        if transaction.type not in (TransactionType.INTERNAL, TransactionType.EXTERNAL):
            raise InvalidOperationError("invalid transaction type")
        sender = self.accounts.get(transaction.sender_acc)
        if not isinstance(sender, BankAccount):
            raise InvalidOperationError("account not found")
        if sender.currency != transaction.currency:
            raise InvalidOperationError("transaction currency must match sender currency")
        amount = _to_money(transaction.summ, "invalid amount")
        if amount <= 0:
            raise InvalidOperationError("amount must be positive")
        fee = self._fee(transaction, amount)
        if transaction.type == TransactionType.EXTERNAL:
            if transaction.receiver_acc in self.accounts:
                raise InvalidOperationError("external receiver belongs to this bank")
            sender.withdraw(amount + fee)
            transaction.fee = fee
            return
        receiver = self.accounts.get(transaction.receiver_acc)
        if not isinstance(receiver, BankAccount) or receiver is sender:
            raise InvalidOperationError("invalid receiver")
        if sender.currency == receiver.currency:
            credit = amount
        else:
            rate = self.exchange_rates.get((sender.currency, receiver.currency))
            rate = _to_money(rate, "exchange rate not found or invalid")
            if rate <= 0:
                raise InvalidOperationError("exchange rate must be positive")
            credit = (amount * rate).quantize(Decimal("0.01"))
        receiver.validate_deposit(credit)
        sender.withdraw(amount + fee)
        try:
            receiver.deposit(credit)
        except Exception:
            sender.cancel_withdrawal(amount + fee)
            raise
        transaction.fee = fee
