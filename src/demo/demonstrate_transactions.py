from decimal import Decimal

from models.transaction_type import TransactionType
from transaction.transaction import Transaction
from transaction.transaction_processor import TransactionProcessor
from transaction.transaction_queue import TransactionQueue


def demonstrate_transactions(bank, sender, clock):
    print("Transactions:")
    receiver = next(account for account in bank.accounts.values()
                    if account is not sender and account.currency == sender.currency
                    and account.status.value == "active")
    queue = TransactionQueue()
    processor = TransactionProcessor(bank.accounts, max_retries=1)
    for number in range(1, 11):
        amount = Decimal("10") if number < 10 else Decimal("1000000")
        transaction = Transaction(str(number), TransactionType.INTERNAL, amount,
                                  sender.currency, Decimal("0"), sender.acc, receiver.acc)
        bank.transactions.append(transaction)
        queue.add(transaction, priority=number)
        print(f"{transaction.ID}: queued, priority={number}, amount={transaction.summ}")
    while len(queue):
        transaction = queue.pop_ready(clock())
        if transaction.ID == "9":
            bank.freeze_account(sender.acc)
        try:
            processor.process(transaction)
        finally:
            if transaction.ID == "9":
                bank.unfreeze_account(sender.acc)
        print(f"{transaction.ID}: {transaction.status.value}, "
              f"fee={transaction.fee}, failed attempts={transaction.failed_attempts}, "
              f"reason={transaction.rejected_reason}")