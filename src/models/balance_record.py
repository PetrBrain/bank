from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from models.currency import Currency


@dataclass(frozen=True)
class BalanceRecord:
    timestamp: datetime
    account_number: str
    client_id: str
    currency: Currency
    operation: str
    delta: Decimal
    balance_after: Decimal

    def to_dict(self):
        return {
            "timestamp": self.timestamp.isoformat(),
            "account_number": self.account_number,
            "client_id": self.client_id,
            "currency": self.currency.value,
            "operation": self.operation,
            "delta": str(self.delta),
            "balance_after": str(self.balance_after),
        }
