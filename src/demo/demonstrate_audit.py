from datetime import datetime, timedelta
from decimal import Decimal

from audit.audit_report import AuditReport
from audit.risk_analyzer import RiskAnalyzer
from client.client import Client
from models.audit_level import AuditLevel
from models.currency import Currency
from models.transaction_type import TransactionType
from transaction.transaction import Transaction
from transaction.transaction_processor import TransactionProcessor


def demonstrate_audit(bank, clock):
    print("Audit and risk analysis:")
    sender_client = Client("Olga", 41, "Ivanova", "Petrovna", {"phone": "+70000000004"})
    receiver_client = Client("Oleg", 35, "Sidorov", "Ivanovich", {})
    for client in (sender_client, receiver_client):
        bank.add_client(client, "secret")
    sender = bank.open_account(sender_client.id, Currency.RUB, 1000000)
    poor = bank.open_account(sender_client.id, Currency.RUB, 100)
    known = bank.open_account(receiver_client.id, Currency.RUB)
    new = bank.open_account(receiver_client.id, Currency.RUB)
    other_new = bank.open_account(receiver_client.id, Currency.RUB)
    frozen = bank.open_account(receiver_client.id, Currency.RUB, 1000)
    bank.freeze_account(frozen.acc)

    processor = TransactionProcessor(bank.accounts, risk_analyzer=RiskAnalyzer(clock=clock),
                                     audit_log=bank.audit_log)
    counter = iter(range(1, 100))

    def transfer(title, source, receiver, amount):
        transaction = Transaction(f"audit-{next(counter)}", TransactionType.INTERNAL, Decimal(amount),
                                  source.currency, Decimal("0"), source.acc, receiver.acc)
        bank.transactions.append(transaction)
        processor.process(transaction)
        print(f"{clock().strftime('%H:%M')} {title}: {transaction.status.value}"
              f"{', ' + transaction.rejected_reason if transaction.rejected_reason else ''}")

    print("Ordinary operations:")
    clock.time = datetime(2026, 1, 2, 12)
    transfer("first transfer to a new receiver", sender, known, 5000)
    transfer("repeat transfer to a known receiver", sender, known, 3000)
    clock.time += timedelta(minutes=15)
    transfer("transfer to a known receiver", sender, known, 2000)
    transfer("one more transfer to a known receiver", sender, known, 1500)
    transfer("reply transfer to a new receiver", known, sender, 500)
    transfer("repeat reply transfer", known, sender, 300)

    print("Suspicious operations:")
    clock.time += timedelta(minutes=30)
    transfer("large amount to a known receiver", sender, known, 100000)
    transfer("large amount to a new receiver", sender, new, 100000)
    clock.time += timedelta(minutes=30)
    for number in range(1, 7):
        transfer(f"frequent transfer {number}", sender, known, 100)
        clock.time += timedelta(minutes=1)

    print("Night operations:")
    clock.time = datetime(2026, 1, 3, 2)
    transfer("night transfer to a known receiver", sender, known, 1000)
    transfer("night transfer to a new receiver", sender, other_new, 1000)
    transfer("night large transfer to a known receiver", sender, known, 100000)

    print("Erroneous operations:")
    clock.time = datetime(2026, 1, 3, 12)
    transfer("withdrawal limit exceeded", poor, known, 90)
    transfer("frozen sender", frozen, known, 10)
    transfer("zero amount", sender, known, 0)
    transfer("transfer to the same account", sender, sender, 100)
    bank.unfreeze_account(frozen.acc)
    transfer("same transfer after unfreeze", frozen, known, 10)

    report = AuditReport(bank.audit_log)
    print()
    print("Report: suspicious operations")
    for entry in report.suspicious_operations():
        factors = ", ".join(factor.value for factor in entry.details["factors"])
        print(f"{entry.timestamp:%Y-%m-%d %H:%M} transaction={entry.transaction_id}, "
              f"account={entry.account_number}, risk={entry.details['risk_level'].value}, "
              f"blocked={entry.details['blocked']}, factors=[{factors}]")

    print()
    print("Report: suspicious bank actions")
    for entry in report.suspicious_actions():
        print(f"{entry.timestamp:%Y-%m-%d %H:%M} {entry.event}: {entry.message}, client={entry.client_id}")

    print()
    print("Report: client risk profile")
    profile = report.client_risk_profile(sender_client.id)
    print(f"Client: {sender_client.last_name} {sender_client.name}")
    print(f"Operations: {profile['operations']}, blocked: {profile['blocked']}, "
          f"risk level: {profile['risk_level'].value}")
    print("Risk levels: " + ", ".join(f"{level.value}={count}"
                                      for level, count in profile["risk_levels"].items()))
    print("Factors: " + ", ".join(f"{factor.value}={count}" for factor, count in profile["factors"].items()))

    print()
    print("Report: error statistics")
    statistics = report.error_statistics()
    print(f"Total errors: {statistics['total']}")
    print(f"By type: {statistics['by_type']}")
    print(f"By event: {statistics['by_event']}")

    print()
    print(f"Audit entries: {len(bank.audit_log)}, "
          f"warnings and above: {len(bank.audit_log.filter(min_level=AuditLevel.WARNING))}, "
          f"critical: {len(bank.audit_log.filter(level=AuditLevel.CRITICAL))}")
    print(f"Audit file: {bank.audit_log.file_path}")
    clock.time = datetime(2026, 1, 1, 12)
