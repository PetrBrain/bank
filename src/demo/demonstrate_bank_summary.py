from collections import Counter
from decimal import Decimal

from audit.audit_report import AuditReport
from models.currency import Currency
from models.transaction_status import TransactionStatus


def demonstrate_bank_summary(bank, client):
    print("Bank summary:")
    print(f"Accounts for {client.name}:")
    for account in bank.search_accounts(client_id=client.id):
        print(account)

    print()
    print(f"Transaction history for {client.name}:")
    account_numbers = set(client.account_numbers)
    for transaction in bank.transactions:
        if transaction.sender_acc in account_numbers or transaction.receiver_acc in account_numbers:
            print(f"{transaction.ID}: {transaction.status.value}, "
                  f"{transaction.summ} {transaction.currency.value}, "
                  f"from={transaction.sender_acc}, to={transaction.receiver_acc}")

    if bank.audit_log is not None:
        print()
        print("Suspicious operations:")
        for entry in AuditReport(bank.audit_log).suspicious_operations():
            factors = ", ".join(factor.value for factor in entry.details["factors"])
            print(f"{entry.transaction_id}: risk={entry.details['risk_level'].value}, "
                  f"blocked={entry.details['blocked']}, factors=[{factors}]")

    print()
    print("Top-3 clients in RUB:")
    for ranked_client, balance in bank.get_clients_ranking(Currency.RUB)[:3]:
        print(f"{ranked_client.name} {ranked_client.last_name}: {balance}")

    print()
    print("Transaction statistics:")
    print(f"Total: {len(bank.transactions)}")
    statuses = Counter(transaction.status for transaction in bank.transactions)
    print("By status: " + ", ".join(f"{status.value}={statuses[status]}" for status in TransactionStatus))
    completed = {}
    for transaction in bank.transactions:
        if transaction.status == TransactionStatus.COMPLETED:
            completed[transaction.currency] = completed.get(transaction.currency, Decimal("0")) + transaction.summ
    for currency, amount in completed.items():
        print(f"Completed in {currency.value}: {amount}")

    print()
    print(f"Total balance in RUB: {bank.get_total_balance(Currency.RUB)}")
