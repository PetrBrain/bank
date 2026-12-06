from datetime import datetime
from decimal import Decimal

from account.bank_account import BankAccount
from errors import AccountClosedError, AccountFrozenError, InsufficientFundsError, InvalidOperationError
from models.transaction_status import TransactionStatus
from models.transaction_type import TransactionType
from utils import _to_money


class TransactionProcessor:
    def __init__(
            self,
            accounts,
            exchange_rates=None,
            max_retries=0,
    ):
        if not isinstance(max_retries, int) or isinstance(max_retries, bool) or max_retries < 0:
            raise InvalidOperationError("invalid retry count")
        self.accounts = accounts
        self.exchange_rates = dict(exchange_rates or {})
        self.max_retries = max_retries
        self.errors = []

    def process(self, transaction):
        if transaction.status != TransactionStatus.PENDING:
            raise InvalidOperationError("transaction is not pending")
        while True:
            try:
                self._execute(transaction)
            except (InsufficientFundsError, AccountFrozenError) as error:
                self.errors.append((transaction.ID, str(error)))
                transaction.failed_attempts += 1
                if transaction.failed_attempts <= self.max_retries:
                    continue
                transaction.rejected_reason = str(error)
                transaction.status = TransactionStatus.REJECTED
            except (InvalidOperationError, AccountClosedError) as error:
                self.errors.append((transaction.ID, str(error)))
                transaction.rejected_reason = str(error)
                transaction.status = TransactionStatus.REJECTED
            else:
                transaction.status = TransactionStatus.COMPLETED
            transaction.finished_at = datetime.now()
            return transaction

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