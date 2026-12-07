import decimal
from datetime import datetime

from models.currency import Currency
from models.transaction_status import TransactionStatus
from models.transaction_type import TransactionType


class Transaction:
    fee: decimal.Decimal
    status: TransactionStatus
    rejected_reason: str
    created_at: datetime
    finished_at: datetime | None

    def __init__(
            self, ID: str, type: TransactionType, summ: decimal.Decimal,
            currency: Currency, sender_acc: str, receiver_acc: str
    ):
        self.ID = ID
        self.type = type
        self.summ = summ
        self.currency = currency
        self.fee = decimal.Decimal("0")
        self.sender_acc = sender_acc
        self.receiver_acc = receiver_acc
        self.status = TransactionStatus.PENDING
        self.rejected_reason = ""
        self.created_at = datetime.now()
        self.finished_at = None
        self.failed_attempts = 0


