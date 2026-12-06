import sys
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from models.currency import Currency
from models.transaction_status import TransactionStatus
from models.transaction_type import TransactionType
from transaction.transaction import Transaction
from transaction.transaction_queue import TransactionQueue


class TransactionQueueTest(unittest.TestCase):
    def setUp(self):
        self.queue = TransactionQueue()
        self.now = datetime(2026, 1, 1, 12)

    def transaction(self, ID):
        return Transaction(ID, next(iter(TransactionType)), Decimal("1"),
                           next(iter(Currency)), Decimal("0"), "a", "b")

    def test_priority_fifo_and_delayed_availability(self):
        low, first, second, delayed = (self.transaction(str(i)) for i in range(4))
        self.queue.add(low, priority=-1)
        self.queue.add(first, priority=2)
        self.queue.add(second, priority=2)
        self.queue.add(delayed, priority=10, execute_at=self.now + timedelta(seconds=1))
        self.assertEqual(len(self.queue), 4)
        self.assertIs(self.queue.pop_ready(self.now), first)
        self.assertIs(self.queue.pop_ready(self.now), second)
        self.assertIs(self.queue.pop_ready(self.now), low)
        self.assertIsNone(self.queue.pop_ready(self.now))
        self.assertIs(self.queue.pop_ready(self.now + timedelta(seconds=1)), delayed)
        self.assertEqual(len(self.queue), 0)

    def test_cancel_and_duplicate_ids(self):
        transaction = self.transaction("same")
        self.queue.add(transaction, execute_at=self.now + timedelta(days=1))
        with self.assertRaises(ValueError):
            self.queue.add(self.transaction("same"))
        self.assertTrue(self.queue.cancel("same"))
        self.assertEqual(transaction.status, TransactionStatus.CANCELLED)
        self.assertIsNotNone(transaction.finished_at)
        self.assertEqual(len(self.queue), 0)
        self.assertFalse(self.queue.cancel("same"))
        self.assertFalse(self.queue.cancel("missing"))
        self.assertIsNone(self.queue.pop_ready(self.now + timedelta(days=2)))
        with self.assertRaises(ValueError):
            self.queue.add(transaction)

    def test_popped_id_cannot_be_added_again(self):
        transaction = self.transaction("one")
        self.queue.add(transaction)
        self.assertIs(self.queue.pop_ready(), transaction)
        self.assertEqual(transaction.status, TransactionStatus.PENDING)
        self.assertIsNone(transaction.finished_at)
        with self.assertRaises(ValueError):
            self.queue.add(transaction)


if __name__ == "__main__":
    unittest.main()