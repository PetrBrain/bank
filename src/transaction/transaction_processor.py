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
    ):
        if not isinstance(max_retries, int) or isinstance(max_retries, bool) or max_retries < 0:
            raise InvalidOperationError("invalid retry count")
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
        transaction.finished_at = datetime.now()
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
        fee = _to_money(transaction.fee, "invalid fee")
        if fee < 0:
            raise InvalidOperationError("fee cannot be negative")
        if transaction.type == TransactionType.EXTERNAL:
            if transaction.receiver_acc in self.accounts:
                raise InvalidOperationError("external receiver belongs to this bank")
            sender.withdraw(amount + fee)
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
        sender.withdraw(amount + fee)
        try:
            receiver.deposit(credit)
        except Exception as error:
            try:
                sender.deposit(amount + fee)
            except Exception as refund_error:
                raise InvalidOperationError(f"deposit failed: {error}; refund failed: {refund_error}") from refund_error
            raise