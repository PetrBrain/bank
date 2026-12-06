from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum

from models.audit_level import AuditLevel


@dataclass(frozen=True)
class AuditEntry:
    timestamp: datetime
    level: AuditLevel
    event: str
    message: str
    client_id: str | None = None
    account_number: str | None = None
    transaction_id: str | None = None
    details: dict = field(default_factory=dict)

    def to_dict(self):
        return {
            "timestamp": self.timestamp.isoformat(),
            "level": self.level.value,
            "event": self.event,
            "message": self.message,
            "client_id": self.client_id,
            "account_number": self.account_number,
            "transaction_id": self.transaction_id,
            "details": _serializable(self.details),
        }


def _serializable(value):
    if isinstance(value, dict):
        return {str(key): _serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_serializable(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value
