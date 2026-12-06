import json
from datetime import datetime
from pathlib import Path

from audit.audit_entry import AuditEntry
from models.audit_level import AuditLevel


class AuditLog:
    """Audit journal: keeps entries in memory and, if a file is given, appends them as JSON Lines."""

    def __init__(
            self,
            file_path=None,
            clock=None,
    ):
        self._entries = []
        self._file_path = Path(file_path) if file_path is not None else None
        self._clock = clock or datetime.now

    @property
    def file_path(self):
        return self._file_path

    @property
    def entries(self):
        return tuple(self._entries)

    def log(self, level, event, message, *, client_id=None, account_number=None,
            transaction_id=None, details=None):
        if not isinstance(level, AuditLevel):
            raise ValueError("level must be an instance of AuditLevel")
        if not isinstance(event, str) or not event:
            raise ValueError("event must be a non-empty string")
        if not isinstance(message, str):
            raise ValueError("message must be a string")
        if details is not None and not isinstance(details, dict):
            raise ValueError("details must be a dict")
        entry = AuditEntry(self._clock(), level, event, message,
                           client_id, account_number, transaction_id, dict(details or {}))
        if self._file_path is not None:
            with self._file_path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(entry.to_dict(), ensure_ascii=False) + "\n")
        self._entries.append(entry)
        return entry

    def filter(self, *, level=None, min_level=None, event=None, client_id=None,
               account_number=None, transaction_id=None, since=None, until=None):
        if level is not None and not isinstance(level, AuditLevel):
            raise ValueError("level must be an instance of AuditLevel")
        if min_level is not None and not isinstance(min_level, AuditLevel):
            raise ValueError("min_level must be an instance of AuditLevel")
        return [entry for entry in self._entries
                if (level is None or entry.level == level)
                and (min_level is None or entry.level.severity >= min_level.severity)
                and (event is None or entry.event == event)
                and (client_id is None or entry.client_id == client_id)
                and (account_number is None or entry.account_number == account_number)
                and (transaction_id is None or entry.transaction_id == transaction_id)
                and (since is None or entry.timestamp >= since)
                and (until is None or entry.timestamp <= until)]

    def __len__(self):
        return len(self._entries)
