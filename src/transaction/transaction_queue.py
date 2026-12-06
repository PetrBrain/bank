from datetime import datetime

from models.transaction_status import TransactionStatus
from transaction.transaction import Transaction


class TransactionQueue:
    def __init__(self):
        self._entries = {}
        self._seen_ids = set()

    def add(self, transaction: Transaction, priority=0, execute_at=None):
        if not isinstance(transaction, Transaction) or transaction.status != TransactionStatus.PENDING:
            raise ValueError("Transaction must be pending")
        if not isinstance(priority, int) or isinstance(priority, bool):
            raise ValueError("Priority must be an integer")
        if execute_at is not None and not isinstance(execute_at, datetime):
            raise ValueError("Execution time must be a datetime")
        if transaction.ID in self._seen_ids:
            raise ValueError("Transaction ID has already been added")
        self._entries[transaction.ID] = (transaction, priority, execute_at)
        self._seen_ids.add(transaction.ID)

    def pop_ready(self, now=None):
        if now is None:
            now = datetime.now()
        ready = (entry for entry in self._entries.values()
                 if entry[2] is None or entry[2] <= now)
        entry = max(ready, key=lambda item: item[1], default=None)
        if entry is None:
            return None
        transaction = entry[0]
        del self._entries[transaction.ID]
        return transaction

    def cancel(self, transaction_id):
        entry = self._entries.pop(transaction_id, None)
        if entry is None:
            return False
        transaction = entry[0]
        transaction.status = TransactionStatus.CANCELLED
        transaction.finished_at = datetime.now()
        return True

    def __len__(self):
        return len(self._entries)